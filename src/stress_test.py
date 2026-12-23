"""Nine-quarter loss projections on a given path of the economy, as in a bank stress test.

A loan's normal chance of loss comes from its age, its length and its type. The economy
moves that chance up or down from where it stood over the last four quarters. The plan in
docs/stress_test_plan.md was committed before anything here was run.

Run:  python src/stress_test.py            (setup years only)
      python src/stress_test.py --test     (adds the test years and the Fed's 2026 paths)
"""
import argparse
import json
from pathlib import Path
from typing import NamedTuple

import duckdb
import matplotlib
import numpy as np
import pandas as pd

from expected_loss import ROOT

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

FED = ROOT / "data" / "fed"
FED_SITE = "https://www.federalreserve.gov/supervisionreg/files/"
HORIZON = 9        # quarters projected, as in the Fed's test
ANCHOR = 4         # the projection starts from the average of the last four quarters
MAX_AGE = 40       # quarters; older loans share one group
LEAN = 5e8         # dollars of weight a small group gives to the average of its kind


def quarter(text: str) -> int:
    """'2025 Q4' as a whole number."""
    year, part = text.split(" Q")
    return int(year) * 4 + int(part) - 1


def label(q: int) -> str:
    return f"{q // 4} Q{q % 4 + 1}"


FIRST, LAST = quarter("2000 Q4"), quarter("2026 Q2")
SETUP = range(quarter("2006 Q4"), quarter("2012 Q4") + 1, 2)
TEST = range(quarter("2015 Q4"), quarter("2023 Q2") + 1, 2)
FED_START = quarter("2025 Q4")

MEASURES = {"jobless": ["jobless"], "spread": ["spread"], "both": ["jobless", "spread"]}
LAGS = (2, 4)


class Version(NamedTuple):
    measures: str
    lag: int


VERSIONS = [Version(m, lag) for m in MEASURES for lag in LAGS]
# The version with the smallest average miss on the setup years, fixed before the test years
# were opened.
CHOSEN = Version("jobless", 2)
CALM_AGAIN = 12    # quarters to drift back to normal once the Fed's path ends
# Months in which the government made the payments. Used only for a second, labelled run.
RELIEF = range(quarter("2020 Q2"), quarter("2021 Q4") + 1)
KEYS = ["age", "term", "revolver", "late"]


def load_quarters(files: list[Path]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Quarterly counts by kind of loan, and what each quarter's open loans went on to lose."""
    con = duckdb.connect()
    con.execute("SET memory_limit = '1200MB'; SET threads = 3; SET preserve_insertion_order = false")
    quoted = "[" + ", ".join("'" + str(f).replace("\\", "/") + "'" for f in files) + "]"
    first = (ROOT / "sql" / "loan_years.sql").read_text().split("-- One row per loan and rep")[0]
    second = (ROOT / "sql" / "loan_quarters.sql").read_text().format(
        first=FIRST, last=LAST, max_age=MAX_AGE, horizon=HORIZON
    )
    for statement in (first.format(files=quoted) + second).split(";"):
        if statement.strip():
            con.execute(statement)
    cells = con.execute("SELECT * FROM quarter_cells ORDER BY ALL").df()
    later = con.execute("SELECT * FROM later_losses ORDER BY ALL").df()
    con.close()
    cells["late"] = (cells["left_q"] == 0).astype(int)
    return cells, later


def load_economy(*names: str) -> pd.DataFrame:
    """Unemployment and the BBB spread by quarter, in points, from the Fed's own files."""
    parts = []
    for name in names:
        t = pd.read_csv(FED / f"2026_Final_{name}.csv")
        parts.append(pd.DataFrame({
            "jobless": t["Unemployment rate"].to_numpy(float),
            "spread": (t["BBB corporate yield"] - t["10-year Treasury yield"]).to_numpy(float),
        }, index=[quarter(d) for d in t["Date"]]))
    return pd.concat(parts)


class Normal:
    """Chance of loss and of early payment in a normal quarter, by kind of loan."""

    def __init__(self, cells: pd.DataFrame):
        sums = cells.groupby(KEYS)[["amount", "amount_lost", "amount_paid", "loss"]].sum()
        kind = sums.groupby(KEYS[1:]).sum()
        prior = kind.reindex(sums.index.droplevel("age")).set_index(sums.index)
        self.table = pd.DataFrame({
            name: (sums[column] + LEAN * prior[column] / prior["amount"]) / (sums["amount"] + LEAN)
            for name, column in (("pd", "amount_lost"), ("paid", "amount_paid"))
        })
        self.kind = pd.DataFrame({
            "pd": kind["amount_lost"] / kind["amount"],
            "paid": kind["amount_paid"] / kind["amount"],
        })
        by_term = cells.groupby("term")[["loss", "amount_lost"]].sum()
        self.severity = by_term["loss"] / by_term["amount_lost"]

    def rates(self, cells: pd.DataFrame) -> pd.DataFrame:
        found = self.table.reindex(pd.MultiIndex.from_frame(cells[KEYS])).reset_index(drop=True)
        spare = self.kind.reindex(pd.MultiIndex.from_frame(cells[KEYS[1:]])).reset_index(drop=True)
        out = found.fillna(spare).fillna(self.kind.mean())
        out["severity"] = cells["term"].map(self.severity).to_numpy()
        return out


def times(cells: pd.DataFrame, normal: Normal) -> pd.Series:
    """Log of real write-offs over the normal number, by the quarter they happened in."""
    expected = normal.rates(cells)["pd"].to_numpy() * cells["amount"].to_numpy()
    sums = pd.DataFrame({
        "q": cells["q"].to_numpy() + 1, "real": cells["amount_lost"].to_numpy(), "normal": expected
    }).groupby("q").sum()
    return np.log(sums["real"] / sums["normal"])


def fit_effects(level: pd.Series, economy: pd.DataFrame, version: Version) -> pd.Series:
    """Effect of one point of each measure on the log level. The wrong sign becomes zero."""
    names = list(MEASURES[version.measures])
    while names:
        x = economy[names].reindex(level.index - version.lag).to_numpy()
        seen = ~np.isnan(x).any(axis=1)  # the Fed's BBB yield starts in late 1988
        sides = np.column_stack([np.ones(seen.sum()), x[seen]])
        solution = np.linalg.lstsq(sides, level.to_numpy()[seen], rcond=None)
        effects = pd.Series(solution[0][1:], index=names)
        if (effects >= 0).all():
            return effects
        names.remove(effects.idxmin())
    return pd.Series(dtype=float)


def path_of_times(
    level: pd.Series, effects: pd.Series, economy: pd.DataFrame, lag: int, start: int, count: int
) -> np.ndarray:
    """How bad each coming quarter is, as a multiple of a normal one."""
    recent = np.arange(start - ANCHOR + 1, start + 1)
    ahead = np.arange(start + 1, start + count + 1)
    moved = np.zeros(count)
    for name, effect in effects.items():
        known = economy[name]
        moved += effect * (known.reindex(ahead - lag).to_numpy() - known.reindex(recent - lag).mean())
    return np.exp(float(level.reindex(recent).mean()) + moved)


def project(book: pd.DataFrame, normal: Normal, multiple: np.ndarray) -> pd.DataFrame:
    """Expected loss of each group of loans in each coming quarter, in dollars."""
    alive, state, out = np.ones(len(book)), book[KEYS].copy(), {}
    for k, times_normal in enumerate(multiple):
        state["age"] = np.minimum(book["age"] + k, MAX_AGE)
        state["late"] = ((book["left_q"] - k) <= 0).astype(int)
        r = normal.rates(state)
        chance = np.clip(r["pd"].to_numpy() * times_normal, 0, 1)
        out[k + 1] = alive * chance * r["severity"].to_numpy() * book["amount"].to_numpy()
        alive = alive * np.clip(1 - chance - r["paid"].to_numpy(), 0, 1)
    return pd.DataFrame(out)


def run_window(
    cells: pd.DataFrame, later: pd.DataFrame, economy: pd.DataFrame, start: int,
    versions: list[Version],
) -> dict[str, object]:
    """Project the loans open at the end of quarter `start`, using only what was known then."""
    past = cells[cells["q"] < start]
    book = cells[cells["q"] == start].reset_index(drop=True)
    normal = Normal(past)
    level = times(past, normal)
    before = cells[cells["q"] == start - HORIZON]
    lost_before = later[(later["q"] == start - HORIZON)]["loss"].sum()
    row: dict[str, object] = {
        "start": label(start),
        "real": later[later["q"] == start]["loss"].sum(),
        "repeat": lost_before / before["amount"].sum() * book["amount"].sum(),
    }
    flat = path_of_times(level, pd.Series(dtype=float), economy, 0, start, HORIZON)
    row["no_economy"] = project(book, normal, flat).to_numpy().sum()
    for v in versions:
        effects = fit_effects(level, economy, v)
        multiple = path_of_times(level, effects, economy, v.lag, start, HORIZON)
        row[f"{v.measures}_{v.lag}"] = project(book, normal, multiple).to_numpy().sum()
    return row


def average_miss(table: pd.DataFrame) -> dict[str, float]:
    """Average distance from the real loss, in percent, ignoring its sign."""
    names = [c for c in table.columns if c not in ("start", "real")]
    return {n: round(100 * float((table[n] / table["real"] - 1).abs().mean()), 1) for n in names}


def windows(
    cells: pd.DataFrame, later: pd.DataFrame, economy: pd.DataFrame, starts: range,
    versions: list[Version],
) -> pd.DataFrame:
    return pd.DataFrame([run_window(cells, later, economy, s, versions) for s in starts])


def average_balance(book: pd.DataFrame, losses: pd.DataFrame, normal: Normal) -> float:
    """Average amount owed over the projection, in dollars, with payments made on time."""
    alive, state = np.ones(len(book)), book[KEYS].copy()
    left = book["left_q"].to_numpy(float)
    rate = 0.07 / 4

    def owed(quarters_left: np.ndarray) -> np.ndarray:
        return 1 - (1 + rate) ** -np.maximum(quarters_left, 0)

    totals = [book["balance"].sum()]
    for k in range(1, HORIZON + 1):
        state["age"] = np.minimum(book["age"] + k - 1, MAX_AGE)
        paid = normal.rates(state)["paid"].to_numpy()
        lost = losses[k].to_numpy() / book["amount"].to_numpy()
        alive = np.clip(alive * (1 - paid) - lost, 0, 1)
        shape = np.where(book["revolver"] == 1, left > k, owed(left - k) / np.maximum(owed(left), 1e-9))
        totals.append(float((book["balance"] * alive * shape).sum()))
    return float(np.mean(totals))


def fed_run(
    cells: pd.DataFrame, later: pd.DataFrame, skip_relief: bool = False
) -> dict[str, object]:
    """The loans open at the end of 2025 on the Fed's two 2026 paths."""
    past = cells[cells["q"] < FED_START]
    book = cells[cells["q"] == FED_START].reset_index(drop=True)
    normal = Normal(past)
    level = times(past, normal)
    used = level[~level.index.isin(RELIEF)] if skip_relief else level
    history = load_economy("Historic_Domestic")
    effects = fit_effects(used, history, CHOSEN)
    late, amount = book["late"].to_numpy() == 1, float(book["amount"].sum())
    out: dict[str, object] = {"effect_per_point": {k: round(float(v), 3) for k, v in effects.items()}}
    for name, file in (("baseline", "Baseline"), ("severe", "Severely_Adverse")):
        economy = pd.concat([history, load_economy(f"Supervisory_{file}_Domestic")])
        count = int(economy.index.max()) + CHOSEN.lag - FED_START
        given = path_of_times(level, effects, economy, CHOSEN.lag, FED_START, count)
        steps = np.linspace(1, 0, CALM_AGAIN + 1)[1:]
        multiple = np.r_[given, 1 + (given[-1] - 1) * steps, np.ones(104 - count - CALM_AGAIN)]
        losses = project(book, normal, multiple)
        nine = losses[list(range(1, HORIZON + 1))].to_numpy().sum()
        year, life = losses[[1, 2, 3, 4]].sum(axis=1).to_numpy(), losses.sum(axis=1).to_numpy()
        balance = average_balance(book, losses, normal)
        out[name] = {
            "highest_multiple": round(float(given[:HORIZON].max()), 2),
            "nine_quarter_loss_m": round(nine / 1e6),
            "nine_quarter_rate_pct": round(100 * nine / balance, 1),
            "ifrs9_m": round(float(np.where(late, life, year).sum()) / 1e6),
            "cecl_m": round(float(life.sum()) / 1e6),
            "first_three_quarters_m": round(losses[[1, 2, 3]].to_numpy().sum() / 1e6),
        }
        out[f"{name}_by_quarter_m"] = [round(float(v) / 1e6, 1) for v in losses.sum()[:HORIZON]]
    seen = later[(later["q"] == FED_START) & (later["ahead"] <= 3)]["loss"].sum()
    out["real_first_three_quarters_m"] = round(float(seen) / 1e6)
    out["loans"] = int(book["loans"].sum())
    out["approved_bn"] = round(amount / 1e9, 1)
    out["balance_bn"] = round(float(book["balance"].sum()) / 1e9, 1)
    return out


def fed_results() -> dict[str, float]:
    """Business loan loss rates the Fed published for its 2026 severely adverse path."""
    table = pd.read_csv(FED / "dfast_2026_business_loans.csv")
    return dict(zip(table["bank"], table["loss_rate_pct"].astype(float), strict=True))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--test", action="store_true", help="also score the test years")
    args = parser.parse_args()
    raw = ROOT / "data" / "raw"
    cache = ROOT / ".tmp"
    cache.mkdir(exist_ok=True)
    if not (cache / "quarter_cells.parquet").exists():
        files = sorted(raw.glob("*.csv")) + sorted((raw / "fy2000s").glob("*.csv"))
        cells, later = load_quarters(files)
        cells.to_parquet(cache / "quarter_cells.parquet")
        later.to_parquet(cache / "later_losses.parquet")
    cells = pd.read_parquet(cache / "quarter_cells.parquet")
    later = pd.read_parquet(cache / "later_losses.parquet")
    economy = load_economy("Historic_Domestic")
    print(len(cells), int(cells["loans"].sum()), cells["q"].min(), cells["q"].max())
    setup = windows(cells, later, economy, SETUP, VERSIONS)
    shown = setup.set_index("start") / 1e6
    print(shown.round(0).to_string(), "\n", average_miss(setup))
    if not args.test:
        return
    test = windows(cells, later, economy, TEST, [CHOSEN])
    print((test.set_index("start") / 1e6).round(0).to_string(), "\n", average_miss(test))
    result = {
        "loan_quarters": int(cells["loans"].sum()),
        "chosen": CHOSEN._asdict(),
        "setup": {"windows": len(setup), "average_miss_pct": average_miss(setup)},
        "test": {"windows": len(test), "average_miss_pct": average_miss(test)},
        "fed_2026": fed_run(cells, later),
        "fed_2026_without_relief_quarters": fed_run(cells, later, skip_relief=True),
        "fed_published_rate_pct": fed_results(),
    }
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
