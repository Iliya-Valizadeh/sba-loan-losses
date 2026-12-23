"""The same loss summaries as pipeline.py, built with PySpark and stored as a Delta Lake table.

Run (needs Java 17):  python src/spark_pipeline.py
Reads data/raw/*.csv, writes the cleaned loans to data/delta/loans (a Delta table
partitioned by approval year), builds the five summaries from that table, and checks them
against the DuckDB results in outputs/. Writes outputs_spark/spark_check.md.
"""

from __future__ import annotations

import glob
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GROUPS = {
    "by_sector": "sector",
    "by_size": "size_band",
    "by_term": "term_band",
    "by_state": "state",
    "by_year": "approval_year",
}


def spark_session(app: str = "sba-loan-losses"):  # type: ignore[no-untyped-def]
    if os.name == "nt":  # Spark on Windows needs HADOOP_HOME set, an empty folder is enough here
        home = ROOT / ".hadoop"
        (home / "bin").mkdir(parents=True, exist_ok=True)
        os.environ.setdefault("HADOOP_HOME", str(home))
    if os.name == "nt":  # Spark on Windows needs winutils.exe and hadoop.dll in .hadoop/bin
        hbin = (ROOT / ".hadoop" / "bin").as_posix()
        os.environ.setdefault("HADOOP_HOME", str(ROOT / ".hadoop"))
        os.environ["PATH"] = hbin + os.pathsep + os.environ["PATH"]
        os.environ["PYSPARK_SUBMIT_ARGS"] = f"--driver-java-options -Djava.library.path={hbin} pyspark-shell"
    from delta import configure_spark_with_delta_pip
    from pyspark.sql import SparkSession

    builder = (
        SparkSession.builder.appName(app)
        .master("local[*]")
        .config("spark.driver.memory", "4g")
        .config("spark.sql.shuffle.partitions", "8")
        .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
        .config("spark.sql.catalog.spark_catalog", "org.apache.spark.sql.delta.catalog.DeltaCatalog")
        # Lets Spark write local files on Windows without Hadoop's winutils.
        .config("spark.hadoop.fs.file.impl", "org.apache.hadoop.fs.RawLocalFileSystem")
        .config("spark.ui.enabled", "false")
    )
    return configure_spark_with_delta_pip(builder).getOrCreate()


def mart_sql_for_spark() -> str:
    """Reuse sql/mart.sql so the two engines apply the same business rules, translating the
    few DuckDB only pieces: read_csv, LEFT, TRY_CAST and CREATE OR REPLACE TABLE."""
    text = (ROOT / "sql" / "mart.sql").read_text(encoding="utf-8")
    text = re.sub(r"FROM read_csv\(\{files\}.*?\)\r?\n", "FROM raw\n", text, flags=re.S)
    text = text.replace("CREATE OR REPLACE TABLE", "CREATE OR REPLACE TEMPORARY VIEW")
    return text


def load_to_delta(spark, files: list[str], delta_path: Path) -> int:  # type: ignore[no-untyped-def]
    raw = (spark.read.option("header", True).option("multiLine", True)
           .option("escape", "\"").csv(files))  # every column stays text, as in DuckDB
    raw.createOrReplaceTempView("raw")
    stmts = [s for s in mart_sql_for_spark().split(";") if s.strip()]
    for s in stmts[:2]:
        spark.sql(s)  # loans, loans_grouped
    (
        spark.table("loans_grouped")
        .write.format("delta")
        .mode("overwrite")
        .partitionBy("approval_year")
        .save(delta_path.as_posix())
    )
    return int(spark.read.format("delta").load(delta_path.as_posix()).count())


def summaries(spark, delta_path: Path, lo: int = 2010, hi: int = 2019) -> dict:  # type: ignore[no-untyped-def]
    spark.read.format("delta").load(delta_path.as_posix()).createOrReplaceTempView("delta_loans")
    spark.sql("SELECT * FROM delta_loans WHERE outcome IN ('paid_in_full','charged_off')").createOrReplaceTempView("resolved")
    return summarise(spark, lo, hi)


def summarise(spark, lo: int = 2010, hi: int = 2019) -> dict:  # type: ignore[no-untyped-def]
    """The five summaries from a view called resolved."""
    out = {}
    for name, col in GROUPS.items():
        a, b = (2010, 2026) if name == "by_year" else (lo, hi)
        out[name] = spark.sql(
            f"""
            SELECT CAST({col} AS STRING) AS group_name,
                   COUNT(*) AS loans,
                   SUM(CASE WHEN outcome = 'charged_off' THEN 1 ELSE 0 END) AS charged_off_loans,
                   ROUND(AVG(CASE WHEN outcome = 'charged_off' THEN 1.0 ELSE 0.0 END), 4) AS loss_rate_by_count,
                   ROUND(SUM(amount) / 1e6, 1) AS dollars_lent_millions,
                   ROUND(SUM(charged_off_amount) / 1e6, 1) AS dollars_lost_millions,
                   ROUND(SUM(charged_off_amount) / SUM(amount), 4) AS loss_rate_by_dollars
            FROM resolved WHERE approval_year BETWEEN {a} AND {b}
            GROUP BY 1 HAVING COUNT(*) >= 200 ORDER BY loss_rate_by_dollars DESC
            """
        ).toPandas()
    return out


def compare(spark_frames: dict, duck_dir: Path) -> list[tuple[str, int, int, float]]:
    import pandas as pd

    rows = []
    for name, sdf in spark_frames.items():
        ddf = pd.read_csv(duck_dir / f"{name}.csv", dtype={"group_name": str})
        m = sdf.merge(ddf, on="group_name", suffixes=("_s", "_d"), how="outer", indicator=True)
        both = m[m["_merge"] == "both"]
        diff = max(
            (both[f"{c}_s"].astype(float) - both[f"{c}_d"].astype(float)).abs().max()
            for c in ("loans", "charged_off_loans", "loss_rate_by_count", "dollars_lost_millions", "loss_rate_by_dollars")
        )
        rows.append((name, len(sdf), int((m["_merge"] != "both").sum()), float(diff)))
    return rows


def main() -> None:
    files = sorted(glob.glob(str(ROOT / "data" / "raw" / "*.csv")))
    if not files:
        sys.exit("No CSV files in data/raw. See README for the download links.")
    delta_path = ROOT / "data" / "delta" / "loans"
    spark = spark_session()
    spark.sparkContext.setLogLevel("ERROR")
    n = load_to_delta(spark, files, delta_path)
    frames = summaries(spark, delta_path)
    res = compare(frames, ROOT / "outputs")
    lines = [
        "# Spark and Delta check",
        "",
        f"Generated by `python src/spark_pipeline.py`. {n:,} cleaned loans written to a Delta table "
        "partitioned by approval year, then summarised with Spark SQL and compared with the DuckDB "
        "results in `outputs/`.",
        "",
        "| Summary | Groups | Groups in one result only | Largest difference |",
        "|---|---|---|---|",
    ]
    lines += [f"| {a} | {b} | {c} | {d:.4f} |" for a, b, c, d in res]
    out = ROOT / "outputs_spark"
    out.mkdir(exist_ok=True)
    (out / "spark_check.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    spark.stop()


if __name__ == "__main__":
    main()
