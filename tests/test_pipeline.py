import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from pipeline import build  # noqa: E402

COLS = ["LocationID", "ApprovalFY", "GrossApproval", "TermInMonths", "BorrState",
        "NaicsCode", "LoanStatus", "GrossChargeOffAmount"]


def make_file(path, rows):
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(COLS)
        w.writerows(rows)


def test_loss_rates_match_hand_count(tmp_path):
    # 300 short construction loans: 100 charged off at 50,000 each, 200 paid.
    # 300 long retail loans: 30 charged off at 50,000 each, 270 paid.
    rows = []
    for i in range(300):
        bad = i < 100
        rows.append([f"c{i}", 2015, 100000, 60, "ON", "236220",
                     "CHGOFF" if bad else "P I F", 50000 if bad else 0])
    for i in range(300):
        bad = i < 30
        rows.append([f"r{i}", 2015, 100000, 240, "ON", "441110",
                     "CHGOFF" if bad else "P I F", 50000 if bad else 0])
    rows.append(["x1", 2015, 100000, 60, "ON", "236220", "EXEMPT", 0])  # open loan, not scored
    f = tmp_path / "loans.csv"
    make_file(f, rows)

    checks = build([str(f)], tmp_path / "out")
    assert checks["loans_scored_2010_2019"] == 600

    import pandas as pd
    term = pd.read_csv(tmp_path / "out" / "by_term.csv").set_index("group_name")
    assert term.loc["1 Up to 7 years", "loss_rate_by_count"] == round(100 / 300, 4)
    assert term.loc["3 Over 10 years", "loss_rate_by_count"] == round(30 / 300, 4)
    assert term.loc["1 Up to 7 years", "loss_rate_by_dollars"] == round(5_000_000 / 30_000_000, 4)
