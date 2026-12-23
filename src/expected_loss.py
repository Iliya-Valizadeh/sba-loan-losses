"""Expected credit loss on US small business loans, 12 months ahead and over the full life.

Two rulebooks ask for different numbers. IFRS 9 wants 12 months of expected loss for a
healthy loan and lifetime loss once its risk has clearly gone up. US CECL wants lifetime
loss for every loan. This file makes both, and tests them on years it never saw.

Run:  python src/expected_loss.py          (tuning years only)
      python src/expected_loss.py --test   (adds the test years and today's book)
"""
import argparse
import json
from pathlib import Path

import duckdb
import matplotlib
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
FIRST_YEAR = 2003          # first reporting date used for training
TUNE_YEARS = range(2008, 2016)
TEST_YEARS = range(2016, 2026)
LAST_YEAR = 2026           # the data stops on 30 September 2026
MAX_AGE = 12               # years; older loans share one group
CATS = ["age", "term", "revolver", "size", "sector", "late"]
# How far to trust last year's miss: 0 ignores it, 1 repeats it in full. Picked on the
# tuning years from 0, 0.5 and 1. The adjustment fades to nothing over FADE years.
CYCLE_POWER = 0.5
FADE = 3  # years; a common choice, set before any lifetime loss was scored
# The loss levels of the crisis (forecasts made in 2008, 2009 and 2010) are replayed in
# the worse case. The better case uses the three mildest years in a row. The weights are
# an assumption, not an estimate.
WEIGHTS = {"base": 0.5, "better": 0.2, "worse": 0.3}
CRISIS = (2008, 2009, 2010)
# A loan moves to lifetime loss once its yearly risk is this many times what the model
# gives a loan of the same kind and age that is not past its end date.
STAGE_2_RATIO = 2.0

CELLS = """
    SELECT report_year, LEAST(age_months // 12, {max_age})::INT AS age,
           CASE WHEN term_months <= 60 THEN 1 WHEN term_months <= 84 THEN 2
                WHEN term_months <= 120 THEN 3 ELSE 4 END AS term,
           (revolver = 'Y')::INT AS revolver,
           CASE WHEN amount < 50000 THEN 1 WHEN amount < 150000 THEN 2
                WHEN amount < 350000 THEN 3 WHEN amount < 1000000 THEN 4 ELSE 5 END AS size,
           CASE WHEN naics2 IN ('44', '45', '72', '23', '48', '49', '62', '54', '81')
                THEN naics2 WHEN naics2 IN ('31', '32', '33') THEN '31' ELSE 'other' END AS sector,
           (age_months >= term_months)::INT AS late,
           LEAST(GREATEST(CEIL((term_months - age_months) / 12), 0), 26)::INT AS years_left,
           COUNT(*) AS loans, SUM(amount) AS amount, SUM(lost) AS lost, SUM(paid) AS paid,
           SUM(amount * lost) AS amount_lost, SUM(loss) AS loss
    FROM loan_years GROUP BY ALL ORDER BY ALL
"""


def load_cells(
    files: list[Path], database: str = ":memory:"
) -> tuple[pd.DataFrame, pd.DataFrame, int]:
    """Loan-year counts by group, the loss each book went on to have, and the loan count."""
    con = duckdb.connect(database)
    con.execute("SET memory_limit = '1200MB'; SET threads = 3")
    quoted = "[" + ", ".join("'" + str(f).replace("\\", "/") + "'" for f in files) + "]"
    sql = (ROOT / "sql" / "loan_years.sql").read_text().format(files=quoted)
    for statement in sql.split(";"):
        if statement.strip():
            con.execute(statement)
    cells = con.execute(CELLS.format(max_age=MAX_AGE)).df()
    later = con.execute("""
        SELECT y AS report_year,
               YEAR(l.loss_date + INTERVAL 3 MONTH) - y AS years_ahead,
               SUM(LEAST(l.loss_amount, l.amount)) AS loss
        FROM ecl_loans l, RANGE(2003, 2027) r(y)
        WHERE l.start_date <= MAKE_DATE(y, 9, 30) AND l.end_date > MAKE_DATE(y, 9, 30)
          AND l.loss_date = l.end_date
        GROUP BY ALL""").df()
    loans = con.execute("SELECT COUNT(*) FROM ecl_loans").fetchone()[0]
    con.close()
    return cells, later, loans


def load_unemployment(path: Path) -> pd.Series:
    """US unemployment each September, by year."""
    table = pd.read_csv(path)
    table.columns = ["date", "rate"]
    table["date"] = pd.to_datetime(table["date"])
    september = table[table["date"].dt.month == 9]
    return pd.Series(september["rate"].to_numpy(), index=september["date"].dt.year)


def design(cells: pd.DataFrame, jobless: pd.Series, change: pd.Series, macro: bool) -> pd.DataFrame:
    """0/1 columns for each group, age split by term, and the two unemployment columns."""
    out = {}
    age_term = cells["age"].astype(str) + "_" + cells["term"].astype(str)
    for name, values in {"age_term": age_term, **{c: cells[c].astype(str) for c in CATS[2:]}}.items():
        for level in LEVELS[name]:
            out[f"{name}_{level}"] = (values == level).to_numpy(np.float32)
    if macro:
        out["jobless"] = ((jobless - 6) / 2).to_numpy(np.float32)
        out["jobless_change"] = (change / 2).to_numpy(np.float32)
    return pd.DataFrame(out, index=cells.index)


LEVELS = {
    "age_term": [f"{a}_{t}" for a in range(MAX_AGE + 1) for t in (1, 2, 3, 4)],
    "revolver": ["1"], "size": ["1", "2", "3", "4", "5"], "late": ["1"],
    "sector": ["44", "45", "72", "23", "48", "49", "62", "54", "81", "31", "other"],
}


class Hazards:
    """Chance that an open loan is written off, or paid off, in the next 12 months."""

    def __init__(self, macro: bool):
        self.macro = macro

    def fit(self, cells: pd.DataFrame, jobless: pd.Series) -> "Hazards":
        now = cells["report_year"].map(jobless)
        x = design(cells, now, now - (cells["report_year"] - 1).map(jobless), self.macro)
        self.models = {}
        for event in ("lost", "paid"):
            hit, miss = cells[event].to_numpy(float), (cells["loans"] - cells[event]).to_numpy(float)
            both, target = pd.concat([x, x]), np.r_[np.ones(len(x)), np.zeros(len(x))]
            weight = np.r_[hit, miss]
            keep = weight > 0
            model = LogisticRegression(C=1.0, max_iter=400)
            self.models[event] = model.fit(both[keep], target[keep], sample_weight=weight[keep])
        # Share of the approved amount that is lost when a loan is written off.
        grouped = cells.groupby(["term", "age"])[["loss", "amount_lost"]].sum()
        by_term = cells.groupby("term")[["loss", "amount_lost"]].sum()
        prior = by_term["loss"] / by_term["amount_lost"]
        # Small groups lean on their term's average: 50 million dollars of weight.
        lean = 5e7
        base = grouped.index.get_level_values("term").map(prior)
        self.severity = (grouped["loss"] + lean * base) / (grouped["amount_lost"] + lean)
        self.fallback = prior
        return self

    def rates(self, cells: pd.DataFrame, now: float, before: float) -> pd.DataFrame:
        ones = pd.Series(1.0, index=cells.index)
        x = design(cells, now * ones, (now - before) * ones, self.macro)
        keys = pd.MultiIndex.from_frame(cells[["term", "age"]])
        severity = self.severity.reindex(keys).to_numpy()
        severity = np.where(np.isnan(severity), cells["term"].map(self.fallback), severity)
        return pd.DataFrame({
            "pd": self.models["lost"].predict_proba(x)[:, 1],
            "paid": self.models["paid"].predict_proba(x)[:, 1],
            "severity": severity,
        }, index=cells.index)

    def lifetime(self, cells: pd.DataFrame, cycle: list[float], years: int = 26) -> pd.DataFrame:
        """Expected loss in each future year, in dollars per group.

        `cycle` scales the yearly chance of loss in years 1, 2, 3 and so on, and is 1
        after it runs out. Loans age one year at a time, and leave the book when they are
        written off or paid.
        """
        alive, state, out = np.ones(len(cells)), cells.copy(), {}
        for k in range(years):
            state["age"] = np.minimum(cells["age"] + k, MAX_AGE)
            state["late"] = np.where(cells["years_left"] - k <= 0, 1, cells["late"])
            r = self.rates(state, 6.0, 6.0)
            chance = np.clip(r["pd"] * (cycle[k] if k < len(cycle) else 1.0), 0, 1)
            out[k + 1] = alive * chance * r["severity"] * cells["amount"]
            alive = alive * np.clip(1 - chance - r["paid"], 0, 1)
        return pd.DataFrame(out)


def dollars(rates: pd.DataFrame, book: pd.DataFrame) -> float:
    """Expected loss in the next 12 months, in millions."""
    return float((rates["pd"] * rates["severity"] * book["amount"]).sum()) / 1e6


def one_year_test(
    cells: pd.DataFrame, jobless: pd.Series, years: range, with_macro: bool = False
) -> pd.DataFrame:
    """At each reporting date, train on finished years only and forecast the next 12 months.

    `ratio` is the real loss over the plain forecast. Last year's ratio is known at the
    reporting date, so the cycle forecast may use it. The first row only supplies it.
    """
    rows, known = [], 1.0
    for year in range(years.start - 1, years.stop):
        past, book = cells[cells["report_year"] < year], cells[cells["report_year"] == year]
        last = cells[cells["report_year"] == year - 1]
        amount, actual = book["amount"].sum() / 1e6, book["loss"].sum() / 1e6
        rates = Hazards(False).fit(past, jobless).rates(book, 6.0, 6.0)
        plain = dollars(rates, book)
        row = {
            "report_year": year,
            "book_bn": amount / 1e3,
            "actual_m": actual,
            "last_rate_m": last["loss"].sum() / last["amount"].sum() * amount,
            "average_rate_m": past["loss"].sum() / past["amount"].sum() * amount,
            "plain_m": plain,
            "cycle_m": plain * known**CYCLE_POWER,
            "auc": auc(rates["pd"], book["lost"], book["loans"] - book["lost"]),
            "ratio": actual / plain,
        }
        if with_macro:
            model = Hazards(True).fit(past, jobless)
            row["macro_m"] = dollars(model.rates(book, jobless[year], jobless[year - 1]), book)
        known = row["ratio"]
        rows.append(row)
    return pd.DataFrame(rows[1:]).reset_index(drop=True)


def fade(start: float) -> list[float]:
    """The cycle adjustment for each future year, moving in even steps back to 1."""
    return [1 + (start - 1) * (FADE - k) / FADE for k in range(FADE)]


def lifetime_test(
    cells: pd.DataFrame, later: pd.DataFrame, jobless: pd.Series, table: pd.DataFrame
) -> pd.DataFrame:
    """Loss on each year's book from the reporting date to the end of the data."""
    rows = []
    for year, ratio in zip(table["report_year"], table["ratio"].shift(1), strict=True):
        if np.isnan(ratio) or year > LAST_YEAR - 5:
            continue
        book, years = cells[cells["report_year"] == year], LAST_YEAR - year
        model = Hazards(False).fit(cells[cells["report_year"] < year], jobless)
        forecast = model.lifetime(book, fade(ratio**CYCLE_POWER), years).to_numpy().sum() / 1e6
        seen = later[(later["report_year"] == year) & later["years_ahead"].between(1, years)]
        actual = seen["loss"].sum() / 1e6
        rows.append({"report_year": int(year), "years": years, "forecast_m": forecast,
                     "actual_m": actual, "miss_pct": 100 * (forecast / actual - 1)})
    return pd.DataFrame(rows)


def todays_book(
    cells: pd.DataFrame, jobless: pd.Series, table: pd.DataFrame
) -> dict[str, object]:
    """Allowance for the loans open on the last reporting date, under both rulebooks."""
    book = cells[cells["report_year"] == LAST_YEAR].reset_index(drop=True)
    # The last year has no outcome yet, and the one before it ends on the reporting date.
    model = Hazards(False).fit(cells[cells["report_year"] < LAST_YEAR], jobless)
    ratios = table.set_index("report_year")["ratio"]
    mild = min(ratios.rolling(3).mean().dropna().index, key=ratios.rolling(3).mean().get)
    paths = {
        "base": fade(float(ratios.iloc[-1]) ** CYCLE_POWER),
        "better": [float(ratios[y]) for y in range(mild - 2, mild + 1)],
        "worse": [float(ratios[y]) for y in CRISIS],
    }
    now = model.rates(book, 6.0, 6.0)["pd"]
    healthy = model.rates(book.assign(late=0), 6.0, 6.0)["pd"]
    stage = np.where(now / healthy >= STAGE_2_RATIO, 2, 1)
    scenarios, one_year, life = {}, 0.0, 0.0
    for name, path in paths.items():
        by_year = model.lifetime(book, path)
        first, total = by_year[1], by_year.sum(axis=1)
        staged = np.where(stage == 2, total, first)
        scenarios[name] = {
            "weight": WEIGHTS[name],
            "cycle": [round(x, 2) for x in path],
            "twelve_month_m": round(float(first.sum()) / 1e6),
            "lifetime_m": round(float(total.sum()) / 1e6),
            "ifrs9_m": round(float(staged.sum()) / 1e6),
        }
        one_year, life = one_year + WEIGHTS[name] * first, life + WEIGHTS[name] * total
    stages = {}
    for number in (1, 2):
        part = stage == number
        stages[f"stage_{number}"] = {
            "loans": int(book["loans"][part].sum()),
            "amount_bn": round(float(book["amount"][part].sum()) / 1e9, 1),
            "allowance_m": round(float((life if number == 2 else one_year)[part].sum()) / 1e6),
        }
    amount = float(book["amount"].sum())
    totals = {k: sum(WEIGHTS[n] * v[f"{k}_m"] for n, v in scenarios.items())
              for k in ("twelve_month", "lifetime", "ifrs9")}
    return {
        "reporting_date": f"{LAST_YEAR}-09-30",
        "approved_bn": round(amount / 1e9, 1),
        "loans": int(book["loans"].sum()),
        "scenarios": scenarios,
        "stages": stages,
        "ifrs9_allowance_m": round(totals["ifrs9"]),
        "cecl_allowance_m": round(totals["lifetime"]),
        "twelve_month_all_m": round(totals["twelve_month"]),
        "ifrs9_pct_of_approved": round(1e8 * totals["ifrs9"] / amount, 2),
        "cecl_pct_of_approved": round(1e8 * totals["lifetime"] / amount, 2),
    }


def auc(score: pd.Series, bad: pd.Series, good: pd.Series) -> float:
    """Chance that a loan that went bad had a higher score than one that did not."""
    t = pd.DataFrame({"s": score, "b": bad, "g": good}).groupby("s").sum().sort_index()
    below = t["g"].cumsum() - t["g"]
    return float((t["b"] * (below + t["g"] / 2)).sum() / (t["b"].sum() * t["g"].sum()))


def errors(table: pd.DataFrame) -> dict[str, float]:
    """Average miss of each method, in percent of the real loss, ignoring its sign."""
    names = [c[:-2] for c in table.columns if c.endswith("_m") and c != "actual_m"]
    miss = {n: (table[f"{n}_m"] / table["actual_m"] - 1).abs().mean() for n in names}
    return {n: round(100 * float(v), 1) for n, v in miss.items()}


def past_end_date(cells: pd.DataFrame) -> dict[str, float]:
    """Yearly loss rate of loans still open past their end date, against all others."""
    known = cells[cells["report_year"] < LAST_YEAR].groupby("late")[["lost", "loans"]].sum()
    rate = 100 * known["lost"] / known["loans"]
    return {"past_end_date_pct": round(float(rate[1]), 1), "others_pct": round(float(rate[0]), 1)}


def chart(table: pd.DataFrame, path: Path) -> None:
    """Real loss each year against the model and against repeating last year's rate."""
    fig, ax = plt.subplots(figsize=(9, 4.6))
    years = table["report_year"] + 1
    lines = [("last_rate_m", "Repeat last year's rate", "#9a9a9a", "--", 1.8),
             ("cycle_m", "Model", "#257de0", "-", 2.2),
             ("actual_m", "Real loss", "#1b1b1b", "-", 2.6)]
    for column, label, colour, style, width in lines:
        ax.plot(years, table[column] / 1e3, color=colour, ls=style, lw=width, label=label)
    split = TEST_YEARS.start + 0.5
    ax.axvline(split, color="#c8c8c8", lw=1)
    top = ax.get_ylim()[1]
    ax.text(split - 0.15, top, "setup years", ha="right", va="top", fontsize=9, color="#666")
    ax.text(split + 0.15, top, "years it never saw", ha="left", va="top", fontsize=9, color="#666")
    ax.set_ylim(0, top * 1.02)
    ax.set_ylabel("Written off in the year to September, $ billion", fontsize=9)
    ax.set_title("After 2016 the model sets aside too much, because it remembers 2008",
                 loc="left", fontsize=12)
    ax.set_xticks(range(int(years.min()), int(years.max()) + 1, 2))
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#ececec")
    ax.legend(frameon=False, fontsize=9, loc="upper right", bbox_to_anchor=(1, 0.93))
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--test", action="store_true", help="also score the test years")
    args = parser.parse_args()
    raw = ROOT / "data" / "raw"
    files = sorted(raw.glob("*.csv")) + sorted((raw / "fy2000s").glob("*.csv"))
    cells, later, loans = load_cells(files)
    jobless = load_unemployment(raw / "macro" / "unrate.csv")
    tuned = one_year_test(cells, jobless, TUNE_YEARS, with_macro=True)
    print(tuned.round(2).to_string(), "\n", errors(tuned))
    if not args.test:
        return
    tested = one_year_test(cells, jobless, TEST_YEARS)
    print(tested.round(2).to_string(), "\n", errors(tested))
    both = pd.concat([tuned, tested], ignore_index=True)
    life = lifetime_test(cells, later, jobless, both)
    print(life.round(1).to_string())
    test_life = life[life["report_year"] >= TEST_YEARS.start]
    result = {
        "loans_read": loans,
        "loan_years": int(cells["loans"].sum()),
        "tuning_years": [TUNE_YEARS.start, TUNE_YEARS.stop - 1],
        "test_years": [TEST_YEARS.start, TEST_YEARS.stop - 1],
        "cycle_power": CYCLE_POWER,
        "average_miss_pct": {"tuning": errors(tuned), "test": errors(tested)},
        "ten_test_years_total_m": {
            c[:-2]: round(float(tested[c].sum())) for c in tested.columns if c.endswith("_m")
        },
        "auc_test_range": [round(float(tested["auc"].min()), 3), round(float(tested["auc"].max()), 3)],
        "lifetime_average_miss_pct": round(float(test_life["miss_pct"].abs().mean()), 1),
        "past_end_date": past_end_date(cells),
        "today": todays_book(cells, jobless, both),
    }
    out = ROOT / "outputs"
    both.round(4).to_csv(out / "ecl_one_year.csv", index=False)
    life.round(2).to_csv(out / "ecl_lifetime.csv", index=False)
    chart(both, out / "chart_expected_loss.png")
    (ROOT / "reports" / "expected_loss.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
