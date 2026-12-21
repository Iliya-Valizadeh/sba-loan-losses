"""95% bootstrap intervals for the headline loss rates.

Run:  python src/loss_intervals.py
Resamples loans (rows) with replacement, 1000 times, fixed seed. Each rate is
dollars charged off divided by dollars lent, the same as the point estimate.
Uses the same loan scope as src/risk_objections.py. Writes reports/loss_intervals.json.
"""
import glob
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from risk_objections import connect  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SHORT, LONG = "1 Up to 7 years", "3 Over 10 years"
RESAMPLES, SEED = 1000, 2026


def load_loans(files):
    """Resolved loans approved 2010 to 2019: amount, charge-off, term band."""
    con = connect(files)
    rows = con.execute("""
        SELECT amount, charged_off_amount, term_band FROM scope
        WHERE outcome IN ('paid_in_full','charged_off')""").fetchall()
    amount = np.array([r[0] for r in rows])
    lost = np.array([r[1] for r in rows])
    band = np.array([r[2] for r in rows])
    return amount, lost, band


def _rates(amount, lost, band, w):
    out = {}
    for name, m in (("overall", slice(None)), ("short", band == SHORT), ("long", band == LONG)):
        lent = float(w[m] @ amount[m])
        out[name] = float(w[m] @ lost[m]) / lent if lent > 0 else float("nan")
    out["gap"] = out["short"] - out["long"]
    return out


def bootstrap(amount, lost, band, resamples=RESAMPLES, seed=SEED):
    n = len(amount)
    rng = np.random.default_rng(seed)
    point = _rates(amount, lost, band, np.ones(n))
    draws = {k: [] for k in point}
    for _ in range(resamples):
        w = rng.multinomial(n, np.full(n, 1.0 / n)).astype(float)  # row counts
        for k, v in _rates(amount, lost, band, w).items():
            draws[k].append(v)
    res = {}
    for k, d in draws.items():
        lo, hi = np.nanpercentile(d, [2.5, 97.5])
        res[k] = dict(point=round(point[k], 4), low=round(float(lo), 4), high=round(float(hi), 4))
    res["gap"]["interval_crosses_zero"] = bool(res["gap"]["low"] <= 0 <= res["gap"]["high"])
    return dict(method="loan-level bootstrap, dollar weighted rate", resamples=resamples,
                seed=seed, loans=n, rates=res)


def main(files, rep_dir: Path):
    rep = bootstrap(*load_loans(files))
    rep_dir.mkdir(exist_ok=True)
    (rep_dir / "loss_intervals.json").write_text(json.dumps(rep, indent=2))
    return rep


if __name__ == "__main__":
    files = sorted(glob.glob(str(ROOT / "data" / "raw" / "*.csv")))
    if not files:
        sys.exit("No CSV files in data/raw. See README for the download links.")
    print(json.dumps(main(files, ROOT / "reports")["rates"], indent=1))
