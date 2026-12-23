"""How the economy moves business loan losses at US banks, for a nine-quarter stress test.

The loan file's write-off dates come in batches, so the effect of the economy is learned
here from the charge-off rate all US commercial banks report (Federal Reserve, from 1985).
The plan in docs/stress_test_plan.md was committed before the data was downloaded. Both
versions picked on the setup years failed their test. The straight line used for the Fed's
paths was picked after that.

Run:  python src/bank_losses.py            (setup years only)
      python src/bank_losses.py --test     (adds the test years)
"""
import argparse

import numpy as np
import pandas as pd

from stress_test import FED, HORIZON, MEASURES, ROOT, Version, average_miss, fit_effects
from stress_test import label, load_economy, path_of_level, path_of_times, quarter

VERSIONS = [Version(m, lag) for m in MEASURES for lag in (0, 1, 2)]
# The smallest average miss on the setup years, fixed before the test years were opened.
CHOSEN = Version("both", 1)
# The fix after the second test, again the smaller miss on the setup years.
LOCKED_FORM = "capped"
# What the Fed run uses. Picked after the locked form failed, so it has no clean test.
FORM = "line"
# Loan types never opened before the fix was fixed: Federal Reserve series and plain name.
OTHER_TYPES = {
    "CORCREXFACBS": "commercial real estate",
    "CORLFRACBS": "leases",
    "CORCCACBS": "credit cards",
    "COROCLACBS": "other consumer loans",
    "CORSFRMACBS": "home mortgages",
}
SETUP = range(quarter("1994 Q4"), quarter("2004 Q4") + 1, 2)
TEST = range(quarter("2007 Q2"), quarter("2023 Q2") + 1, 2)


def load_rates(series: str = "CORBLACBS") -> pd.Series:
    """Loans written off each quarter, percent of balances, at a yearly rate."""
    name = "business_loan_charge_offs" if series == "CORBLACBS" else series
    table = pd.read_csv(FED / f"{name}.csv")
    dates = pd.to_datetime(table["observation_date"])
    rates = pd.Series(table[series].to_numpy(float), index=dates.dt.year * 4 + dates.dt.quarter - 1)
    return rates.dropna()


def one_window(
    rates: pd.Series, economy: pd.DataFrame, start: int, versions: list[Version]
) -> dict[str, object]:
    """Loss over the nine quarters after `start`, in percent, from what was known then."""
    known = np.log(rates[rates.index <= start])
    row: dict[str, object] = {
        "start": label(start),
        "real": rates.reindex(range(start + 1, start + HORIZON + 1)).sum() / 4,
        "repeat": rates.reindex(range(start - HORIZON + 1, start + 1)).sum() / 4,
        "held_flat": path_of_times(known, pd.Series(dtype=float), economy, 0, start, HORIZON).sum() / 4,
    }
    for v in versions:
        effects = fit_effects(known, economy, v)
        row[f"{v.measures}_{v.lag}"] = path_of_times(known, effects, economy, v.lag, start, HORIZON).sum() / 4
    return row


def projection(
    known: pd.Series, economy: pd.DataFrame, form: str, start: int, count: int = HORIZON
) -> np.ndarray:
    """Loss rate in each coming quarter with the chosen measures and lag.

    "line" adds the effect of the economy to the rate. "capped" multiplies the rate, but no
    measure may leave the range seen so far.
    """
    if form == "line":
        effects = fit_effects(known, economy, CHOSEN)
        return np.maximum(path_of_level(known, effects, economy, CHOSEN.lag, start, count), 0)
    seen = economy[economy.index <= start]
    held = economy.clip(lower=seen.min(), upper=seen.max(), axis=1)
    level = np.log(known.clip(lower=0.01))
    return path_of_times(level, fit_effects(level, held, CHOSEN), held, CHOSEN.lag, start, count)


def fixed_window(rates: pd.Series, economy: pd.DataFrame, start: int, forms: list[str]) -> dict[str, object]:
    known = rates[rates.index <= start]
    row: dict[str, object] = {
        "start": label(start),
        "real": rates.reindex(range(start + 1, start + HORIZON + 1)).sum() / 4,
        "repeat": rates.reindex(range(start - HORIZON + 1, start + 1)).sum() / 4,
        "held_flat": known.iloc[-4:].mean() * HORIZON / 4,
    }
    return row | {f: projection(known, economy, f, start).sum() / 4 for f in forms}


def miss_in_points(table: pd.DataFrame) -> dict[str, float]:
    """Average distance from the real nine-quarter loss, in points of the balance."""
    names = [c for c in table.columns if c not in ("start", "real")]
    return {n: round(float((table[n] - table["real"]).abs().mean()), 2) for n in names}


def windows(
    rates: pd.Series, economy: pd.DataFrame, starts: range, versions: list[Version]
) -> pd.DataFrame:
    return pd.DataFrame([one_window(rates, economy, s, versions) for s in starts])


def type_windows(economy: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """The test starts on every loan type, with the locked form and the straight line."""
    return {
        name: pd.DataFrame([
            fixed_window(load_rates(series), economy, s, [LOCKED_FORM, FORM]) for s in TEST
        ])
        for series, name in {"CORBLACBS": "business loans", **OTHER_TYPES}.items()
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--test", action="store_true", help="also score the test years")
    args = parser.parse_args()
    rates, economy = load_rates(), load_economy("Historic_Domestic")
    setup = windows(rates, economy, SETUP, VERSIONS)
    print(setup.set_index("start").round(2).to_string(), "\n", average_miss(setup))
    fixes = pd.DataFrame([fixed_window(rates, economy, s, ["line", "capped"]) for s in SETUP])
    print(fixes.set_index("start").round(2).to_string(), "\n", average_miss(fixes))
    if not args.test:
        return
    test = windows(rates, economy, TEST, [CHOSEN])
    print(test.set_index("start").round(2).to_string(), "\n", average_miss(test))
    for name, table in type_windows(economy).items():
        print(f"\n{name}\n{table.set_index('start').round(2).T.to_string()}\n{miss_in_points(table)}")


if __name__ == "__main__":
    main()
