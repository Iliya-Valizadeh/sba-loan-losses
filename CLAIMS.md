# Claims

Every number in README.md and where it comes from. Re-run `python src/pipeline.py`, `python src/delta_store.py` and `python src/spark_pipeline.py` to reproduce.

| Claim in README | Value | Source |
|---|---|---|
| Loans in the cleaned table | 949,395 | outputs/checks.json `loans_total` |
| Resolved loans approved 2010 to 2019 | 432,275 | outputs/checks.json `loans_scored_2010_2019` |
| Dollars lent by those loans | $149.1 billion | sum of `dollars_lent_millions` in outputs/by_term.csv (149,074.1) |
| Dollars lost | $5.4 billion | sum of `dollars_lost_millions` in outputs/by_term.csv (5,367.1) |
| Overall loss per dollar | 3.6 cents | outputs/checks.json `loss_rate_scored_loans` 0.036 |
| Up to 7 years | 9.5 cents | outputs/by_term.csv 0.0946 |
| Over 10 years | 1.3 cents | outputs/by_term.csv 0.0130 |
| About seven times | 7.3x | 0.0946 / 0.0130 |
| Under $50,000 | 6.8 cents | outputs/by_size.csv 0.0682 |
| Over $1 million | 2.5 cents | outputs/by_size.csv 0.0249 |
| Construction | 5.7 cents | outputs/by_sector.csv 0.0568 |
| Arts and recreation | 5.5 cents | outputs/by_sector.csv 0.0548 |
| Restaurants and hotels | 3.6 cents, $26.9 billion lent (largest sector) | outputs/by_sector.csv 0.036, 26,941.2 |
| Loans still open 2010 to 2019 | about 46,700 | outputs/checks.json `still_open` 46,688 |
| Rate if all open loans end fine | 3.0 cents | outputs/checks.json `loss_rate_if_open_loans_all_fine` 0.0297 |
| DuckDB run time | under ten seconds | timed 4.7 s on Dec 19 2026, one run on a laptop |
| Delta table files | 17 | outputs/delta_check.md |
| Delta vs DuckDB | exact match | outputs/delta_check.md, largest difference 0.0000 |
| PySpark version | 3.5 (3.5.3) | outputs/spark_check.md |
| Spark vs DuckDB | all loan counts match, rates within 0.0001 | outputs/spark_check.md |
