"""The public forecast uses only released numbers and is never rewritten."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import public_forecast as pf  # noqa: E402
from stress_test import load_economy, quarter  # noqa: E402


@pytest.fixture()
def made_up() -> tuple[dict[str, pd.Series], pd.DataFrame]:
    economy = load_economy("Historic_Domestic")
    index = np.arange(quarter("1990 Q1"), quarter("2025 Q3") + 1)
    effect = economy["jobless"].reindex(index - 1).to_numpy()
    return {n: pd.Series(0.2 * effect, index=index) for n in pf.TYPES.values()}, economy


def test_forecast_is_for_the_first_unreleased_quarter(made_up) -> None:
    out = pf.forecast(*made_up)
    assert out["quarter"] == "2025 Q4" and out["last_released_quarter"] == "2025 Q3"


def test_later_quarters_of_the_economy_change_nothing(made_up) -> None:
    rates, economy = made_up
    changed = economy.copy()
    changed.loc[changed.index > quarter("2025 Q3")] += 50
    assert pf.forecast(rates, economy) == pf.forecast(rates, changed)


def test_score_waits_for_the_fed_then_measures_the_distance(made_up) -> None:
    rates, economy = made_up
    said = pf.forecast(rates, economy)
    assert pf.score(said, rates) is None
    q = quarter("2025 Q4")
    released = {n: pd.concat([r, pd.Series([1.0], index=[q])]) for n, r in rates.items()}
    row = pf.score(said, released)["by_type"]["business loans"]
    assert row["model_miss"] == pytest.approx(abs(said["yearly_loss_rate_pct"]["business loans"]["model"] - 1))


def test_newer_spreads_are_moved_to_the_feds_level() -> None:
    history = load_economy("Historic_Domestic")
    index = [*pf.BRIDGE, quarter("2026 Q1")]
    bbb = pd.Series([*(history["spread"].reindex(pf.BRIDGE) + 0.3), 2.0], index=index)
    out = pf.extend(history, pd.Series(4.4, index=index), bbb)
    assert out.loc[quarter("2026 Q1"), "spread"] == pytest.approx(1.7)
    assert out.loc[quarter("2025 Q4"), "jobless"] == history["jobless"].iloc[-1]
