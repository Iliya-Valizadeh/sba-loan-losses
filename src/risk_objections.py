"""Answer three bank-reviewer objections with numbers from the SBA 7(a) files.

Run:  python src/risk_objections.py
Reuses sql/mart.sql, so the loan filters match src/pipeline.py exactly.
Writes outputs/risk_open_loans.csv, risk_term_controls.csv, risk_lender_share.csv
and reports/risk_objections.json.
"""
import glob
import json
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
LO, HI = 2010, 2019
SECTORS = ["Construction", "Restaurants and hotels", "Retail",
           "Professional services", "Health care"]


def connect(files):
    con = duckdb.connect()
    con.execute("SET memory_limit='1GB'")
    con.execute("SET threads=2")
    sql = (ROOT / "sql" / "mart.sql").read_text()
    # Keep three more raw columns by patching the same SELECT, so the loan
    # filters and groups stay exactly those of mart.sql (LocationID is a
    # lender location, not a unique loan key, so a join would multiply rows).
    marker = "    CAST(GrossApproval AS DOUBLE)                      AS amount,\n"
    assert marker in sql
    sql = sql.replace(marker, marker +
        "    TRY_CAST(SBAGuaranteedApproval AS DOUBLE)          AS guaranteed,\n"
        "    RevolverStatus                                     AS revolver,\n"
        "    CollateralInd                                      AS collateral,\n")
    quoted = "[" + ", ".join("'" + f.replace("\\", "/") + "'" for f in files) + "]"
    for stmt in sql.format(files=quoted).split(";"):
        if stmt.strip():
            con.execute(stmt)
    con.execute(f"""
        CREATE OR REPLACE TABLE scope AS
        SELECT *, LEAST(1.0, GREATEST(0.0, COALESCE(guaranteed, 0) / amount)) AS guar_share
        FROM loans_grouped
        WHERE approval_year BETWEEN {LO} AND {HI}
    """)
    return con


def q1_open(con):
    """Loss rate bounds. Middle case: open loans lose at the rate of closed
    loans in the same term band and approval year (dollar weighted)."""
    con.execute("""
        CREATE OR REPLACE TABLE cell AS
        SELECT term_band, approval_year,
               SUM(charged_off_amount) / SUM(amount) AS r
        FROM scope WHERE outcome IN ('paid_in_full','charged_off')
        GROUP BY 1, 2
    """)
    rows = con.execute("""
        WITH x AS (
          SELECT s.term_band,
                 SUM(CASE WHEN outcome IN ('paid_in_full','charged_off') THEN amount END) AS lent,
                 SUM(CASE WHEN outcome IN ('paid_in_full','charged_off') THEN charged_off_amount END) AS lost,
                 SUM(CASE WHEN outcome = 'still_open' THEN amount END) AS open_amt,
                 SUM(CASE WHEN outcome = 'still_open' THEN amount * c.r END) AS open_exp,
                 SUM((outcome = 'still_open')::INT) AS open_loans
          FROM scope s JOIN cell c USING (term_band, approval_year)
          GROUP BY ROLLUP (s.term_band))
        SELECT COALESCE(term_band, 'All loans'), open_loans,
               lost / lent                              AS closed_only,
               lost / (lent + open_amt)                 AS lower_bound,
               (lost + open_exp) / (lent + open_amt)    AS middle_case
        FROM x ORDER BY 1
    """).fetchall()
    return [dict(group=r[0], open_loans=int(r[1]), closed_only=round(r[2], 4),
                 lower_bound=round(r[3], 4), middle_case=round(r[4], 4)) for r in rows]


def rate_by(con, extra_col, where="TRUE"):
    return con.execute(f"""
        SELECT {extra_col} AS g, term_band, COUNT(*) AS loans,
               ROUND(SUM(charged_off_amount) / SUM(amount), 4) AS loss_rate
        FROM scope WHERE outcome IN ('paid_in_full','charged_off') AND {where}
        GROUP BY 1, 2 HAVING COUNT(*) >= 200 ORDER BY 1, 2
    """).fetchall()


def q2_controls(con):
    out = []
    for dim, col, where in [
        ("size_band", "size_band", "TRUE"),
        ("sector", "sector", "sector IN (%s)" % ",".join(f"'{s}'" for s in SECTORS)),
        ("collateral", "COALESCE(collateral, 'blank')", "TRUE"),
        ("revolver", "COALESCE(revolver, 'blank')", "TRUE"),
    ]:
        for g, t, n, r in rate_by(con, col, where):
            out.append(dict(dimension=dim, group=g, term_band=t, loans=int(n), loss_rate=float(r)))
    # Mix of loans: share with collateral flag and share in real estate by term band.
    mix = con.execute("""
        SELECT term_band,
               ROUND(AVG((collateral = 'Y')::INT), 4) AS share_collateral_y,
               ROUND(AVG((sector = 'Real estate and rental')::INT), 4) AS share_real_estate_sector,
               ROUND(AVG((revolver IN ('1','Y'))::INT), 4) AS share_revolver,
               ROUND(MEDIAN(amount), 0) AS median_amount
        FROM scope WHERE outcome IN ('paid_in_full','charged_off')
        GROUP BY 1 ORDER BY 1
    """).fetchall()
    # Direct standardisation: loss rate of each term band if it had the same
    # size band x sector mix as all loans.
    std = con.execute("""
        WITH cellr AS (
          SELECT term_band, size_band, sector,
                 SUM(charged_off_amount) / SUM(amount) AS r
          FROM scope WHERE outcome IN ('paid_in_full','charged_off')
          GROUP BY 1,2,3),
        w AS (
          SELECT size_band, sector, SUM(amount) AS d
          FROM scope WHERE outcome IN ('paid_in_full','charged_off') GROUP BY 1,2),
        both_ AS (
          SELECT c.term_band, c.r, w.d FROM cellr c JOIN w USING (size_band, sector))
        SELECT term_band, ROUND(SUM(r * d) / SUM(d), 4) FROM both_ GROUP BY 1 ORDER BY 1
    """).fetchall()
    return out, mix, std


def q3_lender(con):
    rows = []
    for dim in ["term_band", "size_band"]:
        for g, lent, gross, lender, share in con.execute(f"""
            SELECT {dim}, SUM(amount), SUM(charged_off_amount),
                   SUM(charged_off_amount * (1 - guar_share)),
                   SUM(guar_share * amount) / SUM(amount)
            FROM scope WHERE outcome IN ('paid_in_full','charged_off')
            GROUP BY ROLLUP ({dim}) ORDER BY 1""").fetchall():
            rows.append(dict(dimension=dim, group=g or "All loans",
                             dollars_lent_millions=round(lent / 1e6, 1),
                             gross_loss_millions=round(gross / 1e6, 1),
                             lender_loss_estimate_millions=round(lender / 1e6, 1),
                             gross_rate=round(gross / lent, 4),
                             lender_rate_estimate=round(lender / lent, 4),
                             avg_guaranteed_share=round(share, 3)))
    return rows


def main(files, out_dir: Path, rep_dir: Path):
    import pandas as pd
    con = connect(files)
    q1 = q1_open(con)
    q2, mix, std = q2_controls(con)
    q3 = q3_lender(con)
    out_dir.mkdir(exist_ok=True)
    rep_dir.mkdir(exist_ok=True)
    pd.DataFrame(q1).to_csv(out_dir / "risk_open_loans.csv", index=False)
    pd.DataFrame(q2).to_csv(out_dir / "risk_term_controls.csv", index=False)
    pd.DataFrame(q3).to_csv(out_dir / "risk_lender_share.csv", index=False)
    rep = dict(open_loans=q1, term_controls=q2,
               mix_by_term=[dict(zip(["term_band", "share_collateral_y", "share_real_estate_sector",
                                      "share_revolver", "median_amount"], m)) for m in mix],
               standardised_by_term=[dict(term_band=t, loss_rate=float(r)) for t, r in std],
               lender_share=q3)
    (rep_dir / "risk_objections.json").write_text(json.dumps(rep, indent=2, default=float))
    return rep


if __name__ == "__main__":
    files = sorted(glob.glob(str(ROOT / "data" / "raw" / "*.csv")))
    if not files:
        sys.exit("No CSV files in data/raw. See README for the download links.")
    main(files, ROOT / "outputs", ROOT / "reports")
    print("wrote outputs/risk_*.csv and reports/risk_objections.json")
