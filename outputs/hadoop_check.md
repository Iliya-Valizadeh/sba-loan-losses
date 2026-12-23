# Hadoop check

949,395 loans read from HDFS, cleaned with the same rules, written back to HDFS as Parquet by approval year and summarised in 42 seconds. YARN ran the job as `application_1797995236987_0001` with Spark 3.5.3, on one GitHub machine.

| Summary | Groups | Groups in one result only | Largest gap to DuckDB |
|---|---|---|---|
| by_sector | 19 | 0 | 0.0001 |
| by_size | 5 | 0 | 0.0000 |
| by_term | 3 | 0 | 0.0000 |
| by_state | 53 | 0 | 0.0001 |
| by_year | 17 | 0 | 0.0001 |
