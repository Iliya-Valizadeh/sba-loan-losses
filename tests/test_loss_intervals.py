import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from loss_intervals import LONG, SHORT, bootstrap  # noqa: E402


def test_interval_contains_point_and_is_repeatable():
    rng = np.random.default_rng(1)
    n = 600
    amount = rng.uniform(10_000, 200_000, n)
    band = np.array([SHORT] * 300 + [LONG] * 300)
    bad = np.concatenate([rng.random(300) < 0.20, rng.random(300) < 0.02])
    lost = np.where(bad, amount * 0.5, 0.0)
    a = bootstrap(amount, lost, band, resamples=200, seed=7)
    b = bootstrap(amount, lost, band, resamples=200, seed=7)
    assert a == b
    for k in ("overall", "short", "long", "gap"):
        r = a["rates"][k]
        assert r["low"] <= r["point"] <= r["high"]
    assert a["rates"]["gap"]["point"] > 0
    assert not a["rates"]["gap"]["interval_crosses_zero"]
    short = amount[:300]
    assert a["rates"]["short"]["point"] == round(float(lost[:300].sum() / short.sum()), 4)
