import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from pipeline import build  # noqa: E402
from spark_pipeline import compare, mart_sql_for_spark  # noqa: E402
from test_pipeline import make_file  # noqa: E402


def test_mart_sql_is_translated_for_spark():
    stmts = mart_sql_for_spark()
    assert len(stmts) == 3
    joined = " ".join(stmts)
    assert "read_csv" not in joined and "FROM raw" in joined
    assert "CREATE OR REPLACE TABLE" not in joined


def test_spark_matches_duckdb_on_a_made_up_file(tmp_path):
    pytest.importorskip("pyspark")
    if not shutil.which("java"):
        pytest.skip("Spark needs Java")
    from spark_pipeline import build as spark_build
    from spark_pipeline import spark_session

    rows = []
    for i in range(400):
        bad = i < 80
        rows.append([f"a{i}", 2012 + i % 2, 100000, 60 if i % 2 else 200, "ON", "236220",
                     "CHGOFF" if bad else "P I F", 30000 if bad else 0])
    f = tmp_path / "loans.csv"
    make_file(f, rows)
    build([str(f)], tmp_path / "out")
    spark = spark_session()
    try:
        n, frames = spark_build(spark, [str(f)])
    finally:
        spark.stop()
    assert n == 400
    for name, groups, only_one, count_gap, value_gap in compare(frames, tmp_path / "out"):
        assert only_one == 0 and count_gap == 0 and value_gap < 1e-9, name
