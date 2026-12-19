import os
import shutil
import sys
from pathlib import Path

import pytest

pytest.importorskip("pyspark")
pytest.importorskip("delta")
if shutil.which("java") is None and not os.environ.get("JAVA_HOME"):
    pytest.skip("Java is not installed", allow_module_level=True)

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from pipeline import build  # noqa: E402
from spark_pipeline import load_to_delta, spark_session, summaries  # noqa: E402
from test_pipeline import make_file  # noqa: E402


def test_spark_summaries_match_duckdb_on_a_small_file(tmp_path):
    rows = []
    for i in range(600):
        bad = i < 180
        rows.append([f"a{i}", 2012 + i % 3, 100000, 60 if i % 2 else 200, "ON", "236220",
                     "CHGOFF" if bad else "P I F", 40000 if bad else 0])
    f = tmp_path / "loans.csv"
    make_file(f, rows)
    build([str(f)], tmp_path / "out")
    spark = spark_session("test")
    try:
        assert load_to_delta(spark, [str(f)], tmp_path / "delta") == 600
        got = summaries(spark, tmp_path / "delta")["by_term"]
    finally:
        spark.stop()
    import pandas as pd
    ref = pd.read_csv(tmp_path / "out" / "by_term.csv")
    m = got.assign(group_name=got["group_name"].astype(str)).merge(
        ref.assign(group_name=ref["group_name"].astype(str)), on="group_name", suffixes=("_s", "_d")
    )
    assert len(m) == len(ref) == len(got) > 0
    assert (m["loans_s"].astype(int) == m["loans_d"]).all()
    gap = (m["loss_rate_by_count_s"].astype(float) - m["loss_rate_by_count_d"]).abs().max()
    assert gap < 1e-4
