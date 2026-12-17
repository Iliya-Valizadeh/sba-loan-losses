"""Build loss summaries from the public SBA 7(a) loan files.

Run:  python src/pipeline.py
Reads data/raw/*.csv (see README for the download links) and writes small
CSV files to outputs/ that load straight into Tableau.
"""
import glob
import json
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
GROUPS = {
    "by_sector": "sector",
    "by_size": "size_band",
    "by_term": "term_band",
    "by_state": "state",
    "by_year": "approval_year",
}


def summary_sql(group_col: str) -> str:
    return f"""
        SELECT {group_col} AS group_name,
               COUNT(*)                                              AS loans,
               SUM((outcome = 'charged_off')::INT)                   AS charged_off_loans,
               ROUND(AVG((outcome = 'charged_off')::INT), 4)         AS loss_rate_by_count,
               ROUND(SUM(amount) / 1e6, 1)                           AS dollars_lent_millions,
               ROUND(SUM(charged_off_amount) / 1e6, 1)               AS dollars_lost_millions,
               ROUND(SUM(charged_off_amount) / SUM(amount), 4)       AS loss_rate_by_dollars
        FROM resolved
        WHERE approval_year BETWEEN {{lo}} AND {{hi}}
        GROUP BY 1
        HAVING COUNT(*) >= 200
        ORDER BY loss_rate_by_dollars DESC
    """


def build(files, out_dir: Path, lo: int = 2010, hi: int = 2019) -> dict:
    con = duckdb.connect()
    sql = (ROOT / "sql" / "mart.sql").read_text()
    quoted = "[" + ", ".join("'" + f.replace("\\", "/") + "'" for f in files) + "]"
    for stmt in sql.format(files=quoted).split(";"):
        if stmt.strip():
            con.execute(stmt)

    out_dir.mkdir(exist_ok=True)
    frames = []
    for name, col in GROUPS.items():
        # The yearly view shows every year. The rest use only the years old
        # enough for most loans to have finished (2010 to 2019).
        a, b = (2010, 2026) if name == "by_year" else (lo, hi)
        df = con.execute(summary_sql(col).format(lo=a, hi=b)).df()
        df.to_csv(out_dir / f"{name}.csv", index=False)
        frames.append(df.assign(view=name))
    # One file with every view stacked, so Tableau needs a single data source.
    import pandas as pd
    pd.concat(frames)[["view", "group_name", "loans", "charged_off_loans",
                       "loss_rate_by_count", "dollars_lent_millions",
                       "dollars_lost_millions", "loss_rate_by_dollars"]
                      ].to_csv(out_dir / "dashboard_data.csv", index=False)

    mix = con.execute(
        "SELECT outcome, COUNT(*) FROM loans_grouped WHERE approval_year BETWEEN ? AND ? GROUP BY 1",
        [lo, hi],
    ).fetchall()
    # If every open loan turned out fine, the loss rate would be this much lower.
    lent, lost, open_amt = con.execute(
        """SELECT COALESCE(SUM(CASE WHEN outcome IN ('paid_in_full','charged_off') THEN amount END), 0),
                  COALESCE(SUM(charged_off_amount), 0),
                  COALESCE(SUM(CASE WHEN outcome = 'still_open' THEN amount END), 0)
           FROM loans_grouped WHERE approval_year BETWEEN ? AND ?""",
        [lo, hi],
    ).fetchone()
    checks = {
        "loss_rate_scored_loans": round(lost / lent, 4) if lent else None,
        "loss_rate_if_open_loans_all_fine": round(lost / (lent + open_amt), 4) if lent else None,
        "loans_total": con.execute("SELECT COUNT(*) FROM loans").fetchone()[0],
        "loans_scored_2010_2019": con.execute(
            "SELECT COUNT(*) FROM resolved WHERE approval_year BETWEEN ? AND ?", [lo, hi]
        ).fetchone()[0],
        "outcome_mix_2010_2019": {k: v for k, v in mix},
    }
    (out_dir / "checks.json").write_text(json.dumps(checks, indent=2))
    return checks


if __name__ == "__main__":
    files = sorted(glob.glob(str(ROOT / "data" / "raw" / "*.csv")))
    if not files:
        sys.exit("No CSV files in data/raw. See README for the download links.")
    print(json.dumps(build(files, ROOT / "outputs"), indent=2))
