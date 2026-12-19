import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from delta_store import clean_loans, summaries_from_delta, write_table  # noqa: E402
from pipeline import build  # noqa: E402
from test_pipeline import make_file  # noqa: E402


def _rows():
    rows = []
    for i in range(300):
        bad = i < 90
        rows.append([f"a{i}", 2012 + i % 3, 100000, 60 if i % 2 else 200, "ON", "236220",
                     "CHGOFF" if bad else "P I F", 40000 if bad else 0])
    return rows


def test_delta_copy_gives_the_same_summaries_as_duckdb(tmp_path):
    f = tmp_path / "loans.csv"
    make_file(f, _rows())
    build([str(f)], tmp_path / "out")
    dt = write_table(clean_loans([str(f)]), tmp_path / "delta")
    assert dt.version() == 0
    assert len(dt.file_uris()) == 3  # one file per approval year
    frames = summaries_from_delta(dt)
    import pandas as pd
    ref = pd.read_csv(tmp_path / "out" / "by_term.csv", dtype={"group_name": str})
    got = frames["by_term"].assign(group_name=lambda d: d["group_name"].astype(str))
    m = got.merge(ref, on="group_name", suffixes=("_d", "_r"))
    assert len(m) == len(ref) == len(got)
    assert (m["loans_d"] == m["loans_r"]).all()
    assert (m["loss_rate_by_dollars_d"] == m["loss_rate_by_dollars_r"]).all()
