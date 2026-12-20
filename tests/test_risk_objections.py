import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from risk_objections import main  # noqa: E402

COLS = ["LocationID", "ApprovalFY", "GrossApproval", "SBAGuaranteedApproval",
        "TermInMonths", "BorrState", "NaicsCode", "LoanStatus",
        "GrossChargeOffAmount", "RevolverStatus", "CollateralInd"]


def test_bounds_and_lender_share_match_hand_count(tmp_path):
    # 250 short loans of 100,000, 75% guaranteed: 50 charged off at 40,000.
    # 25 more short loans of 100,000 are still open.
    rows = []
    for i in range(250):
        bad = i < 50
        rows.append([f"s{i}", 2015, 100000, 75000, 60, "ON", "236220",
                     "CHGOFF" if bad else "P I F", 40000 if bad else 0, "0", "Y"])
    for i in range(25):
        rows.append([f"o{i}", 2015, 100000, 75000, 60, "ON", "236220",
                     "EXEMPT", 0, "0", "Y"])
    f = tmp_path / "loans.csv"
    with open(f, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(COLS)
        w.writerows(rows)

    rep = main([str(f)], tmp_path / "out", tmp_path / "rep")
    allrow = [r for r in rep["open_loans"] if r["group"] == "All loans"][0]
    assert allrow["closed_only"] == 0.08
    assert allrow["lower_bound"] == round(2_000_000 / 27_500_000, 4)
    assert allrow["middle_case"] == 0.08
    lender = [r for r in rep["lender_share"]
              if r["dimension"] == "term_band" and r["group"] == "All loans"][0]
    assert lender["lender_rate_estimate"] == 0.02
