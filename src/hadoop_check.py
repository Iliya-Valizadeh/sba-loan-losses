"""The Spark job again, with the files on HDFS and YARN handing out the work.

Run by .github/workflows/hadoop.yml on one GitHub machine with a real Hadoop install:
    spark-submit --master yarn src/hadoop_check.py hdfs:///sba/raw outputs/hadoop_check.md

It is one machine, so it shows that the job runs on Hadoop and gives the same answer. It says
nothing about speed on a real cluster.
"""
import sys
import time
from pathlib import Path

from spark_pipeline import ROOT, compare, mart_sql_for_spark, summarise


def main() -> None:
    from pyspark.sql import SparkSession

    source, report = sys.argv[1], Path(sys.argv[2])
    began = time.time()
    spark = SparkSession.builder.appName("sba-loan-losses-on-hadoop").getOrCreate()
    spark.sparkContext.setLogLevel("ERROR")
    raw = (spark.read.option("header", True).option("multiLine", True)
           .option("escape", "\"").csv(f"{source}/*.csv"))
    raw.createOrReplaceTempView("raw")
    for statement in [s for s in mart_sql_for_spark().split(";") if s.strip()][:2]:
        spark.sql(statement)
    table = source.rsplit("/", 1)[0] + "/loans"
    spark.table("loans_grouped").write.mode("overwrite").partitionBy("approval_year").parquet(table)
    loans = spark.read.parquet(table)
    loans.where("outcome IN ('paid_in_full', 'charged_off')").createOrReplaceTempView("resolved")
    rows = compare(summarise(spark), ROOT / "outputs")
    count, app = loans.count(), spark.sparkContext.applicationId
    lines = [
        "# Hadoop check",
        "",
        f"{count:,} loans read from HDFS, cleaned with the same rules, written back to HDFS as "
        f"Parquet by approval year and summarised in {time.time() - began:.0f} seconds. YARN ran the "
        f"job as `{app}` with Spark {spark.version}, on one GitHub machine.",
        "",
        "| Summary | Groups | Groups in one result only | Largest gap to DuckDB |",
        "|---|---|---|---|",
    ]
    lines += [f"| {name} | {groups} | {lonely} | {gap:.4f} |" for name, groups, lonely, gap in rows]
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    spark.stop()
    if not app.startswith("application_") or any(r[2] or r[3] > 0.0002 for r in rows):
        sys.exit("The Hadoop run does not match DuckDB, or YARN did not run it.")


if __name__ == "__main__":
    main()
