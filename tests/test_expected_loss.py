import csv
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import expected_loss as el  # noqa: E402

COLS = ["FirstDisbursementDate", "PaidInFullDate", "ChargeOffDate", "GrossApproval",
        "TermInMonths", "InitialInterestRate", "GrossChargeOffAmount", "LoanStatus",
        "RevolverStatus", "ApprovalFY", "NaicsCode"]


def loan(start, paid="", lost="", amount=100000, term=60, loss=0, status="EXEMPT"):
    return [start, paid, lost, amount, term, 6.0, loss, status, "0", 2005, "722511"]


def load(tmp_path, rows):
    path = tmp_path / "loans.csv"
    with open(path, "w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(COLS)
        writer.writerows(rows)
    return el.load_cells([path])


def test_each_loan_counts_only_while_open_and_its_loss_lands_in_one_year(tmp_path):
    cells, later, loans = load(tmp_path, [
        loan("2005-01-15", lost="2008-02-01", loss=40000, status="CHGOFF"),
        loan("2005-01-15", paid="2007-06-01", status="P I F"),
        loan("2005-01-15"),
    ])
    assert loans == 3
    by_year = cells.groupby("report_year")[["loans", "lost", "paid", "loss"]].sum()
    # Open on 30 September of 2005 and 2006 for all three, then two, then one.
    assert by_year.loc[2005, "loans"] == 3
    assert by_year.loc[2007, "loans"] == 2
    assert by_year.loc[2008, "loans"] == 1
    # The write-off in February 2008 is in the 12 months after 30 September 2007.
    assert by_year.loc[2007, "loss"] == 40000
    assert by_year["loss"].sum() == 40000
    assert by_year.loc[2006, "paid"] == 1
    # Seen from September 2005 the same loss is three reporting years away.
    assert later.set_index(["report_year", "years_ahead"]).loc[(2005, 3), "loss"] == 40000


def test_loan_past_its_end_date_is_marked(tmp_path):
    cells, _, _ = load(tmp_path, [loan("2005-01-15", term=24)])
    late = cells.set_index("report_year")["late"]
    assert late[2006] == 0
    assert late[2007] == 1


def made_up_book(years=range(2003, 2012), chance=0.04):
    """Groups with a known yearly chance of loss, paid at 10% and losing half."""
    rows = []
    for year in years:
        for age in range(4):
            rows.append({"report_year": year, "age": age, "term": 3, "revolver": 0, "size": 3,
                         "sector": "44", "late": 0, "years_left": 8 - age, "loans": 10000,
                         "amount": 1e9, "lost": chance * 10000, "paid": 1000,
                         "amount_lost": chance * 1e9, "loss": chance * 5e8})
    return pd.DataFrame(rows)


JOBLESS = pd.Series(6.0, index=range(2000, 2030))


def test_model_recovers_a_known_loss_rate():
    book = made_up_book()
    rates = el.Hazards(False).fit(book, JOBLESS).rates(book, 6.0, 6.0)
    assert rates["pd"].to_numpy() == pytest.approx(0.04, abs=0.002)
    assert rates["severity"].to_numpy() == pytest.approx(0.5, abs=0.001)


def test_lifetime_loss_starts_at_one_year_and_only_grows():
    book = made_up_book()
    model = el.Hazards(False).fit(book, JOBLESS)
    today = book[book["report_year"] == 2011].reset_index(drop=True)
    by_year = model.lifetime(today, [1.0])
    assert by_year[1].sum() / 1e6 == pytest.approx(el.dollars(model.rates(today, 6, 6), today))
    assert (by_year.to_numpy() >= 0).all()
    assert by_year.to_numpy().sum() < today["amount"].sum()
    # A worse first year raises the total by less than its own rise: those loans are gone.
    worse = model.lifetime(today, [2.0])
    assert worse[1].sum() == pytest.approx(2 * by_year[1].sum())
    assert worse[2].sum() < by_year[2].sum()


def test_forecast_never_uses_the_year_it_is_scored_on():
    book = made_up_book()
    changed = book.copy()
    changed.loc[changed["report_year"] == 2010, ["lost", "amount_lost", "loss"]] *= 5
    before = el.one_year_test(book, JOBLESS, range(2009, 2011)).set_index("report_year")
    after = el.one_year_test(changed, JOBLESS, range(2009, 2011)).set_index("report_year")
    for name in ("last_rate_m", "average_rate_m", "plain_m", "cycle_m"):
        assert before.loc[2010, name] == pytest.approx(after.loc[2010, name])
    assert after.loc[2010, "actual_m"] == pytest.approx(5 * before.loc[2010, "actual_m"])


def test_cycle_fades_back_to_normal():
    assert el.fade(4.0) == [4.0, 3.0, 2.0]
    assert el.fade(1.0) == [1.0, 1.0, 1.0]


def test_auc_is_one_when_every_bad_loan_scores_higher():
    score = pd.Series([0.1, 0.2, 0.9])
    bad, good = pd.Series([0, 0, 5]), pd.Series([10, 10, 0])
    assert el.auc(score, bad, good) == pytest.approx(1.0)
    assert el.auc(-score, bad, good) == pytest.approx(0.0)


def test_staged_allowance_sits_between_the_two_simple_ones():
    book = made_up_book(range(2003, 2027))
    late = book[book["age"] == 3].assign(late=1, years_left=0, lost=4000.0)
    late["amount_lost"], late["loss"] = 0.4 * late["amount"], 0.2 * late["amount"]
    cells = pd.concat([book, late], ignore_index=True)
    table = pd.DataFrame({"report_year": range(2008, 2026), "ratio": np.linspace(1.4, 0.8, 18)})
    today = el.todays_book(cells, JOBLESS, table)
    assert today["twelve_month_all_m"] < today["ifrs9_allowance_m"] < today["cecl_allowance_m"]
    assert today["stages"]["stage_2"]["loans"] == 10000
    assert sum(s["weight"] for s in today["scenarios"].values()) == pytest.approx(1)
