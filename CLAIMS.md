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
| Open loans, all end fine, up to 7 years / over 10 years | 9.0 cents / 1.0 cent | outputs/risk_open_loans.csv `lower_bound` 0.0902, 0.0100 |
| Open loans follow closed rate, overall | 3.4 cents | outputs/risk_open_loans.csv `middle_case` 0.0337 |
| Open loans follow closed rate, up to 7 years / over 10 years | 9.6 cents / 1.2 cents | outputs/risk_open_loans.csv `middle_case` 0.0958, 0.0124 |
| Short vs long ratio, open loans end fine / follow closed rate | 9 times / 7.7 times | 0.0902 / 0.0100, 0.0958 / 0.0124 |
| Open loans by length band | 25,433 over 10 years, 3,076 up to 7 years | outputs/risk_open_loans.csv `open_loans` |
| Mid size band, short vs long | 12.3 vs 1.4 cents | outputs/risk_term_controls.csv, size_band 4 Over 350K to 1M: 0.1228, 0.0136 |
| Under $50,000, short vs long | 6.9 vs 4.1 cents, 1,395 long loans | outputs/risk_term_controls.csv 0.0695, 0.0405, loans 1,395 |
| Five sectors, short loans / long loans | 7.1 to 15.3 cents / 0.7 to 1.6 cents | outputs/risk_term_controls.csv, sector rows |
| Long loans to real estate firms | 4.1 percent | reports/risk_objections.json `share_real_estate_sector` 0.0413 |
| Collateral flag Yes, long / short loans | 91 percent / 63 percent | reports/risk_objections.json `share_collateral_y` 0.9104, 0.6272 |
| Short loans with / without collateral flag | 9.5 / 9.2 cents | outputs/risk_term_controls.csv collateral 0.0951, 0.0924 |
| Long loans with / without collateral flag | 1.3 / 1.5 cents | outputs/risk_term_controls.csv 0.0128, 0.0149 |
| Same size and sector mix, short / long | 14.6 / 1.4 cents | reports/risk_objections.json `standardised_by_term` 0.1460, 0.0139 |
| Short loans that are revolving lines | 52 percent | reports/risk_objections.json `share_revolver` 0.5201 |
| Short loans not revolving | 12.7 cents | outputs/risk_term_controls.csv revolver N 0.1267 |
| Average guaranteed share | 74 percent | outputs/risk_lender_share.csv `avg_guaranteed_share` 0.74 |
| Lender share of loss, estimated | 0.9 cents, $1.4 billion | outputs/risk_lender_share.csv 0.0094, 1,399.7 |
| Lender share, up to 7 years / over 10 years | 2.8 / 0.3 cents | outputs/risk_lender_share.csv 0.0275, 0.0029 |
| Lender share, under $50,000 / over $1 million | 3.0 / 0.6 cents | outputs/risk_lender_share.csv 0.0303, 0.0057 |
| Guarantee share, under $50,000 / up to 7 years | 54 percent / 67 percent | outputs/risk_lender_share.csv 0.544, 0.665 |
| Lender-share ratio short vs long | about 9 times | 0.0275 / 0.0029 (9.5) |
| 95% interval, overall loss per dollar | 3.5 to 3.7 cents | reports/loss_intervals.json `rates.overall` 0.0352, 0.0368. Reproduce: `python src/loss_intervals.py` |
| 95% interval, up to 7 years | 9.2 to 9.7 cents | reports/loss_intervals.json `rates.short` 0.0922, 0.097. Reproduce: `python src/loss_intervals.py` |
| 95% interval, over 10 years | 1.2 to 1.4 cents | reports/loss_intervals.json `rates.long` 0.0121, 0.0139. Reproduce: `python src/loss_intervals.py` |
| Short minus long gap, with 95% interval | 8.2 cents (7.9 to 8.4) | reports/loss_intervals.json `rates.gap` 0.0816, 0.079, 0.0843, does not cross zero. Reproduce: `python src/loss_intervals.py` |
| Bootstrap size | 1,000 resamples | reports/loss_intervals.json `resamples`, seed 2026 |
