"""How the economy moves business loan losses at US banks, for a nine-quarter stress test.

The loan file's write-off dates come in batches, so the effect of the economy is learned
here from the charge-off rate all US commercial banks report (Federal Reserve, from 1985).
The plan in docs/stress_test_plan.md was committed before the data was downloaded.

Run:  python src/bank_losses.py            (setup years only)
      python src/bank_losses.py --test     (adds the test years)
"""
import argparse
import json

import numpy as np
import pandas as pd

from stress_test import FED, HORIZON, MEASURES, ROOT, Version, average_miss, fit_effects
from stress_test import label, load_economy, path_of_times, quarter

VERSIONS = [Version(m, lag) for m in MEASURES for lag in (0, 1, 2)]
# The smallest average miss on the setup years, fixed before the test years were opened.
CHOSEN = Version("both", 1)
SETUP = range(quarter("1994 Q4"), quarter("2004 Q4") + 1, 2)
TEST = range(quarter("2007 Q2"), quarter("2023 Q2") + 1, 2)


def load_rates() -> pd.Series:
    """Business loans written off each quarter, percent of balances, at a yearly rate."""
    table = pd.read_csv(FED / "business_loan_charge_offs.csv")
    dates = pd.to_datetime(table["observation_date"])
    return pd.Series(table["CORBLACBS"].to_numpy(float), index=dates.dt.year * 4 + dates.dt.quarter - 1)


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


def windows(
    rates: pd.Series, economy: pd.DataFrame, starts: range, versions: list[Version]
) -> pd.DataFrame:
    return pd.DataFrame([one_window(rates, economy, s, versions) for s in starts])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--test", action="store_true", help="also score the test years")
    args = parser.parse_args()
    rates, economy = load_rates(), load_economy("Historic_Domestic")
    setup = windows(rates, economy, SETUP, VERSIONS)
    print(setup.set_index("start").round(2).to_string(), "\n", average_miss(setup))
    if not args.test:
        return
    test = windows(rates, economy, TEST, [CHOSEN])
    print(test.set_index("start").round(2).to_string(), "\n", average_miss(test))


if __name__ == "__main__":
    main()
