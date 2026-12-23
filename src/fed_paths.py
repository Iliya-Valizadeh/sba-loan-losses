"""The Federal Reserve's 2026 stress test paths, run on US business loans and on this loan book.

Losses at US banks follow the straight line from src/bank_losses.py. This loan book moves by
the same multiple from where its own losses stood in 2025. Writes every number the README uses
to reports/stress_test.json, plus small files that let SAS and R redo the work.

Run:  python src/fed_paths.py
"""
import json

import duckdb
import matplotlib
import numpy as np
import pandas as pd

import bank_losses as bank
import stress_test as st
from expected_loss import ROOT

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

PATHS = {"baseline": "Supervisory_Baseline", "severe": "Supervisory_Severely_Adverse"}
CALM_AGAIN = 12     # quarters to drift back to normal once the Fed's path ends
LONGEST = 104       # quarters left on the longest loans
OUT = ROOT / "outputs"


def bank_paths(rates: pd.Series, start: int) -> pd.DataFrame:
    """Loss rate on US business loans in each coming quarter, yearly percent, on both paths."""
    history = st.load_economy("Historic_Domestic")
    known = rates[rates.index <= start]
    out = {}
    for name, file in PATHS.items():
        economy = pd.concat([history, st.load_economy(f"{file}_Domestic")])
        count = int(economy.index.max()) + bank.CHOSEN.lag - start
        out[name] = bank.projection(known, economy, bank.FORM, start, count)
    return pd.DataFrame(out, index=range(start + 1, start + count + 1))


def without_covid(rates: pd.Series, economy: pd.DataFrame, start: int) -> dict[str, object]:
    """The severe path again, with the effects learned without 2020 Q2 to 2021 Q4."""
    known = rates[rates.index <= start]
    kept = known[~known.index.isin(range(st.quarter("2020 Q2"), st.quarter("2021 Q4") + 1))]
    effects = st.fit_effects(kept, economy, bank.CHOSEN)
    severe = pd.concat([economy, st.load_economy(f"{PATHS['severe']}_Domestic")])
    path = st.path_of_level(known, effects, severe, bank.CHOSEN.lag, start, st.HORIZON)
    return {
        "effect_per_point": {k: round(float(v), 3) for k, v in effects.items()},
        "severe_nine_quarter_loss_pct": round(float(np.maximum(path, 0).sum()) / 4, 2),
    }


def average_balance(book: pd.DataFrame, losses: pd.DataFrame, normal: st.Normal) -> float:
    """Average amount owed over the nine quarters, in dollars, with payments made on time.

    A yearly rate of 7% stands in for each loan's own rate here. It only sets how fast the
    balance falls over these nine quarters.
    """
    alive, state = np.ones(len(book)), book[st.KEYS].copy()
    left = book["left_q"].to_numpy(float)

    def owed(quarters_left: np.ndarray) -> np.ndarray:
        return 1 - (1 + 0.07 / 4) ** -np.maximum(quarters_left, 0)

    totals = [book["balance"].sum()]
    for k in range(1, st.HORIZON + 1):
        state["age"] = np.minimum(book["age"] + k - 1, st.MAX_AGE)
        paid = normal.rates(state)["paid"].to_numpy()
        lost = losses[k].to_numpy() / book["amount"].to_numpy()
        alive = np.clip(alive * (1 - paid) - lost, 0, 1)
        shape = np.where(book["revolver"] == 1, left > k, owed(left - k) / np.maximum(owed(left), 1e-9))
        totals.append(float((book["balance"] * alive * shape).sum()))
    return float(np.mean(totals))


def loan_book(
    cells: pd.DataFrame, later: pd.DataFrame, rates: pd.Series, paths: pd.DataFrame, start: int
) -> dict[str, object]:
    """Losses and amounts to set aside for the loans open at the end of quarter `start`."""
    past = cells[cells["q"] < start]
    book = cells[cells["q"] == start].reset_index(drop=True)
    normal = st.Normal(past)
    recent = range(start - st.ANCHOR + 1, start + 1)
    # A plain average, like the bank model's own start, so one quiet quarter cannot drag it down.
    level = float(np.exp(st.times(past, normal).reindex(recent)).mean())
    late = book["late"].to_numpy() == 1
    out: dict[str, object] = {
        "loans": int(book["loans"].sum()),
        "approved_bn": round(float(book["amount"].sum()) / 1e9, 1),
        "balance_bn": round(float(book["balance"].sum()) / 1e9, 1),
        "recent_multiple": round(level, 2),
    }
    for name in PATHS:
        given = level * paths[name].to_numpy() / float(rates.reindex(recent).mean())
        steps = np.linspace(1, 0, CALM_AGAIN + 1)[1:]
        rest = np.ones(LONGEST - len(given) - CALM_AGAIN)
        losses = st.project(book, normal, np.r_[given, 1 + (given[-1] - 1) * steps, rest])
        nine = float(losses[list(range(1, st.HORIZON + 1))].to_numpy().sum())
        year, life = losses[[1, 2, 3, 4]].sum(axis=1).to_numpy(), losses.sum(axis=1).to_numpy()
        out[name] = {
            "highest_multiple": round(float(given[:st.HORIZON].max()), 2),
            "nine_quarter_loss_m": round(nine / 1e6),
            "nine_quarter_rate_pct": round(100 * nine / average_balance(book, losses, normal), 1),
            "ifrs9_m": round(float(np.where(late, life, year).sum()) / 1e6),
            "cecl_m": round(float(life.sum()) / 1e6),
            "first_three_quarters_m": round(losses[[1, 2, 3]].to_numpy().sum() / 1e6),
        }
    seen = later[(later["q"] == start) & (later["ahead"] <= 3)]["loss"].sum()
    out["real_first_three_quarters_m"] = round(float(seen) / 1e6)
    return out


def default_cells() -> pd.DataFrame:
    """Loans from 2010 to 2019 and how many were written off within three years."""
    files = sorted((ROOT / "data" / "raw").glob("*.csv"))
    quoted = "[" + ", ".join("'" + str(f).replace("\\", "/") + "'" for f in files) + "]"
    con = duckdb.connect()
    con.execute("SET memory_limit = '1200MB'; SET threads = 3")
    for name, first in (("mart.sql", 2), ("loan_years.sql", 1)):
        text = (ROOT / "sql" / name).read_text(encoding="utf-8")
        for statement in text.split(";")[:first]:
            con.execute(statement.format(files=quoted))
    out = con.execute((ROOT / "sql" / "early_losses.sql").read_text(encoding="utf-8")).df()
    con.close()
    return out


def fit_logit(cells: pd.DataFrame, steps: int = 25) -> pd.Series:
    """Logistic regression on counts. The first group of each kind is the comparison."""
    x = pd.get_dummies(cells[["term_band", "size_band", "sector"]], drop_first=True, prefix_sep="=")
    x.insert(0, "start", 1.0)
    a, n, y = x.to_numpy(float), cells["loans"].to_numpy(float), cells["written_off"].to_numpy(float)
    beta = np.zeros(a.shape[1])
    for _ in range(steps):
        p = 1 / (1 + np.exp(-a @ beta))
        step = np.linalg.solve(a.T @ (a * (n * p * (1 - p))[:, None]), a.T @ (y - n * p))
        beta += step
    if np.abs(step).max() > 1e-10:
        raise ValueError("the write-off odds did not settle")
    return pd.Series(beta, index=x.columns)


def draw(rates: pd.Series, paths: pd.DataFrame, start: int) -> None:
    fig, ax = plt.subplots(figsize=(9, 4.6))
    shown = rates[rates.index <= start]
    ax.plot(shown.index / 4, shown, color="#3b4252", lw=1.8)
    for name, color, text in (("severe", "#b3261e", "Severe path"), ("baseline", "#2a6f97", "Baseline")):
        line = pd.concat([shown.iloc[-1:], paths[name].iloc[:st.HORIZON]])
        ax.plot(line.index / 4, line, color=color, lw=2.2)
        ax.annotate(f"{text}\n{line.max():.1f}% at the peak", (line.index[-1] / 4, line.iloc[-1]),
                    xytext=(7, 0), textcoords="offset points", color=color, va="center",
                    fontsize=10, fontweight="bold")
    ax.set_title("US business loans written off each year, and the Fed's two paths for 2026 to 2028",
                 loc="left", fontsize=12, fontweight="bold")
    ax.set_ylabel("percent of balances")
    ax.set_ylim(0, 3.1)
    ax.set_xlim(1985, 2036)
    ax.set_xticks(range(1985, 2030, 5))
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#e5e7eb")
    fig.tight_layout()
    fig.savefig(OUT / "chart_fed_paths.png", dpi=150)
    plt.close(fig)


def main() -> None:
    cells, later = st.load_cached()
    economy, rates, start = st.load_economy("Historic_Domestic"), bank.load_rates(), st.FED_START
    loan_setup = st.windows(cells, later, economy, st.SETUP, st.VERSIONS)
    loan_test = st.windows(cells, later, economy, st.TEST, [st.CHOSEN])
    bank_setup = bank.windows(rates, economy, bank.SETUP, bank.VERSIONS)
    bank_test = bank.windows(rates, economy, bank.TEST, [bank.CHOSEN])
    forms = pd.DataFrame([bank.fixed_window(rates, economy, s, ["line", "capped"]) for s in bank.SETUP])
    types = bank.type_windows(economy)
    crisis, covid = ["2007 Q2", "2007 Q4", "2008 Q2", "2008 Q4"], ["2018 Q2", "2018 Q4", "2019 Q2", "2019 Q4", "2020 Q2"]
    paths = bank_paths(rates, start)
    effects = st.fit_effects(rates[rates.index <= start], economy, bank.CHOSEN)
    published = pd.read_csv(st.FED / "dfast_2026_business_loans.csv").set_index("bank")["loss_rate_pct"]
    logit_cells = default_cells()
    logit = fit_logit(logit_cells)
    nine = paths.iloc[:st.HORIZON]
    worst = rates.rolling(st.HORIZON).sum() / 4
    report = {
        "loan_file_test": {
            "windows": len(loan_test), "setup_miss_pct": st.average_miss(loan_setup),
            "test_miss_pct": st.average_miss(loan_test),
        },
        "bank_test": {
            "windows": len(bank_test), "setup_miss_pct": st.average_miss(bank_setup),
            "test_miss_pct": st.average_miss(bank_test),
        },
        "fixed_forms": {
            "setup_miss_pct": st.average_miss(forms),
            "test_miss_points": {k: bank.miss_in_points(t) for k, t in types.items()},
            "crisis_miss_points": {k: bank.miss_in_points(t[t["start"].isin(crisis)]) for k, t in types.items()},
            "covid_miss_points": {k: bank.miss_in_points(t[t["start"].isin(covid)]) for k, t in types.items()},
        },
        "fed_2026": {
            "effect_per_point": {k: round(float(v), 3) for k, v in effects.items()},
            "nine_quarter_loss_pct": {k: round(float(nine[k].sum()) / 4, 2) for k in PATHS},
            "highest_yearly_rate_pct": {k: round(float(nine[k].max()), 2) for k in PATHS},
            "published_by_the_fed_pct": published.to_dict(),
            "without_covid_quarters": without_covid(rates, economy, start),
            "worst_nine_quarters": {"loss_pct": round(float(worst.max()), 2), "last": st.label(int(worst.idxmax()))},
            "real_2026_pct": {st.label(q): float(rates[q]) for q in range(start + 1, start + 4)},
            "loan_book": loan_book(cells, later, rates, paths, start),
        },
        "written_off_odds": {
            "loans": int(logit_cells["loans"].sum()),
            "over_10_years_against_up_to_7": round(float(np.exp(logit["term_band=3 Over 10 years"])), 3),
        },
    }
    (ROOT / "reports" / "stress_test.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    tidy = pd.concat([t.assign(loan_type=k) for k, t in types.items()])
    tidy[["loan_type", "start", "real", "repeat", "held_flat", "capped", "line"]].round(3).to_csv(
        OUT / "stress_test_windows.csv", index=False)
    logit_cells.to_csv(OUT / "written_off_counts.csv", index=False)
    checks = {f"{k}_{st.label(q)}": v for k in PATHS for q, v in nine[k].items()}
    checks |= {f"effect_{k}": v for k, v in effects.items()} | {f"logit_{k}": v for k, v in logit.items()}
    pd.Series(checks, name="value").rename_axis("name").round(8).to_csv(OUT / "numbers_to_recheck.csv")
    draw(rates, paths, start)
    print(json.dumps(report["fed_2026"], indent=1))
    print(json.dumps(report["written_off_odds"]), len(logit_cells), len(checks))


if __name__ == "__main__":
    main()
