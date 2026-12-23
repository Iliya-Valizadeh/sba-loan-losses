import csv
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import bank_losses as bank  # noqa: E402
import fed_paths  # noqa: E402
import stress_test as st  # noqa: E402

COLS = ["FirstDisbursementDate", "PaidInFullDate", "ChargeOffDate", "GrossApproval",
        "TermInMonths", "InitialInterestRate", "GrossChargeOffAmount", "LoanStatus",
        "RevolverStatus", "ApprovalFY", "NaicsCode"]


def load(tmp_path, rows):
    path = tmp_path / "loans.csv"
    with open(path, "w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(COLS)
        writer.writerows(rows)
    return st.load_quarters([path])


def test_quarters_are_whole_numbers_and_read_back():
    assert st.quarter("2025 Q4") - st.quarter("2025 Q1") == 3
    assert st.label(st.quarter("2008 Q1")) == "2008 Q1"


def test_a_loss_lands_in_its_quarter_and_the_balance_is_paid_down(tmp_path):
    lost = ["2010-01-15", "", "2011-02-15", 100000, 60, 6.0, 40000, "CHGOFF", "0", 2010, "722511"]
    paid = ["2010-01-15", "2012-02-15", "", 100000, 60, 6.0, 0, "P I F", "0", 2010, "722511"]
    cells, later = load(tmp_path, [lost, paid])
    row = cells[cells["lost"] > 0].iloc[0]
    assert st.label(int(row["q"])) == "2010 Q4" and row["loss"] == 40000
    assert int(cells["paid"].sum()) == 1
    ten = cells[cells["q"] == st.quarter("2010 Q4")]
    assert ten["loans"].sum() == 2
    # 10 of 60 payments made on two loans at 6%
    r = 0.06 / 12
    left = 200000 * ((1 + r) ** 60 - (1 + r) ** 10) / ((1 + r) ** 60 - 1)
    assert ten["balance"].sum() == pytest.approx(left, rel=1e-6)
    seen = later[later["q"] == st.quarter("2010 Q1")]
    assert seen["loss"].sum() == 40000 and seen["ahead"].iloc[0] == 4


def test_an_effect_with_the_wrong_sign_becomes_zero():
    q = np.arange(8000, 8040)
    rng = np.random.default_rng(0)
    economy = pd.DataFrame({"jobless": rng.normal(6, 1, 40), "spread": rng.normal(2, 1, 40)}, index=q)
    level = pd.Series(0.5 * economy["jobless"] - 0.3 * economy["spread"])
    effects = st.fit_effects(level, economy, st.Version("both", 0))
    assert list(effects.index) == ["jobless"] and effects["jobless"] > 0


def test_a_flat_economy_keeps_the_level_of_the_last_four_quarters():
    q = np.arange(8000, 8040)
    economy = pd.DataFrame({"jobless": 5.0, "spread": 2.0}, index=q)
    level = pd.Series(np.log(np.r_[np.full(16, 9.0), np.full(4, 2.0)]), index=q[:20])
    path = st.path_of_times(level, pd.Series({"jobless": 1.0}), economy, 1, 8019, 9)
    assert path == pytest.approx(np.full(9, 2.0))


def test_the_line_cannot_go_below_zero_or_run_away():
    rates, history = bank.load_rates(), st.load_economy("Historic_Domestic")
    start = st.quarter("2007 Q2")
    line = bank.projection(rates[rates.index <= start], history, "line", start)
    log = bank.one_window(rates, history, start, [bank.CHOSEN])["both_1"]
    assert (line >= 0).all() and line.sum() / 4 < 10 < log


def test_published_numbers_come_from_the_committed_files():
    """Everything about US banks can be redone without the big loan files."""
    report = json.loads((ROOT / "reports" / "stress_test.json").read_text())
    paths = fed_paths.bank_paths(bank.load_rates(), st.FED_START).iloc[:st.HORIZON]
    want = report["fed_2026"]["nine_quarter_loss_pct"]
    assert {k: round(float(paths[k].sum()) / 4, 2) for k in want} == want
    checks = pd.read_csv(ROOT / "outputs" / "numbers_to_recheck.csv").set_index("name")["value"]
    assert checks["severe_2027 Q1"] == pytest.approx(paths["severe"].loc[st.quarter("2027 Q1")], abs=1e-7)
    counts = pd.read_csv(ROOT / "outputs" / "written_off_counts.csv")
    logit = fed_paths.fit_logit(counts)
    assert checks["logit_term_band=3 Over 10 years"] == pytest.approx(logit["term_band=3 Over 10 years"], abs=1e-7)


def test_the_locked_form_is_reported_next_to_the_one_in_use():
    report = json.loads((ROOT / "reports" / "stress_test.json").read_text())
    economy = st.load_economy("Historic_Domestic")
    leases = bank.type_windows(economy)["leases"]
    assert bank.miss_in_points(leases) == report["fixed_forms"]["test_miss_points"]["leases"]
    assert report["fixed_forms"]["test_miss_points"]["commercial real estate"]["capped"] > 50
