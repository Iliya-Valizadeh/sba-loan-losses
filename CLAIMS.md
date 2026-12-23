# Claims

Every number in README.md and where it comes from. Re-run `python src/pipeline.py`, `python src/expected_loss.py --test`, `python src/delta_store.py`, `python src/fed_paths.py` and `python src/spark_pipeline.py` to reproduce.

| Claim | Value | Source |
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
| Loans in the expected loss model | 1,413,544 | reports/expected_loss.json `loans_read` |
| Open book on September 30, 2026 | $170.4 billion, 296,406 loans | reports/expected_loss.json `today.approved_bn`, `today.loans` |
| IFRS 9 amount | $1.5 billion, 0.87% | reports/expected_loss.json `today.ifrs9_allowance_m` 1,486, `today.ifrs9_pct_of_approved` |
| CECL amount | $9.1 billion, 5.32% | reports/expected_loss.json `today.cecl_allowance_m` 9,068, `today.cecl_pct_of_approved` |
| CECL over IFRS 9 | about six times | 9,068 / 1,486 (6.1) |
| Written off within 12 months, past the end date / others | 13.4% / 1.8% | reports/expected_loss.json `past_end_date`, all reporting dates from 2003 to 2025 |
| Loans in the higher stage | 6,096 | reports/expected_loss.json `today.stages.stage_2.loans` |
| Scenario weights | 50%, 20%, 30% | reports/expected_loss.json `today.scenarios.*.weight` (my assumption) |
| IFRS 9 amount in the crisis case alone | $2.2 billion | reports/expected_loss.json `today.scenarios.worse.ifrs9_m` 2,249 |
| Ranking in the test years | 73% to 81% | reports/expected_loss.json `auc_test_range` 0.728, 0.808, by group of loans |
| Average miss of the one-year forecast, 2016 to 2025 | 48.9% | reports/expected_loss.json `average_miss_pct.test.cycle` |
| Average miss when repeating last year's rate | 33.6% | reports/expected_loss.json `average_miss_pct.test.last_rate` |
| Ten test years, expected / real | $10.1 / $7.0 billion | reports/expected_loss.json `ten_test_years_total_m` 10,136, 6,957 |
| Every test year milder than expected | 10 of 10 | outputs/ecl_one_year.csv, `cycle_m` above `actual_m` from 2016 to 2025 |
| Lifetime loss, books of 2016 to 2021 | about twice the real loss | reports/expected_loss.json `lifetime_average_miss_pct` 101.0 |
| Average miss in the setup years, with / without unemployment | 48.0% / 34.6% | reports/expected_loss.json `average_miss_pct.tuning` macro, plain |
| Stress test: business loans at US banks over nine quarters, baseline / severe | 1.4% / 4.9% | reports/stress_test.json `fed_2026.nine_quarter_loss_pct` 1.44, 4.89 |
| Business loan losses the Fed published for 32 banks, severe path | 9.0% | data/fed/dfast_2026_business_loans.csv, from the Fed's 2026 stress test results |
| Unemployment on the severe path | 10% | data/fed/2026_Final_Supervisory_Severely_Adverse_Domestic.csv, highest value |
| Loans open at the end of 2025 | 294,734 | reports/stress_test.json `fed_2026.loan_book.loans` |
| Their nine-quarter loss, baseline / severe | $1.8 billion / $5.9 billion | reports/stress_test.json `nine_quarter_loss_m` 1,839, 5,866 |
| Set aside under IFRS 9, baseline / severe | $1.4 billion / $3.1 billion | reports/stress_test.json `ifrs9_m` 1,448, 3,055 |
| Set aside under CECL, baseline / severe | $9.9 billion / $14.6 billion | reports/stress_test.json `cecl_m` 9,896, 14,628 |
| Loan file test, with unemployment / without | 53.2% / 49.1% average miss over 16 starts | reports/stress_test.json `loan_file_test.test_miss_pct` |
| Second version started in June 2007, forecast / real | 195% / 3.0% | `python src/bank_losses.py --test`, row 2007 Q2 (195.37, 2.98) |
| Straight line against no change, six loan types, 33 starts | closer on 6 of 6 | reports/stress_test.json `fixed_forms.test_miss_points` |
| The same around Covid | worse on 5 of 6 | reports/stress_test.json `fixed_forms.covid_miss_points` |
| Loss on these loans in the first three quarters of 2026, real / baseline | $692 million / $541 million | reports/stress_test.json `real_first_three_quarters_m`, `first_three_quarters_m` |
| Numbers redone in R | 45 | `Rscript r/recheck.R` in CI, outputs/numbers_to_recheck.csv |
| Numbers redone in SAS | 45, 0 different, largest gap 4.549E-09 | `sas/stress_test.sas` run on SAS OnDemand on December 22, 2026, outputs/sas_check.md |
| SAS bank loss line | -0.42528, 0.09137 and 0.36872 on 148 quarters, R-squared 0.3808 | outputs/sas_check.md |
| Hadoop run, groups that match DuckDB | 97 of 97, rates within 0.0001 | outputs/hadoop_check.md (19 + 5 + 3 + 53 + 17), made by .github/workflows/hadoop.yml |
| Worst nine quarters for business loans since 1985 | 4.4% | reports/stress_test.json `worst_nine_quarters` 4.36, ending 2010 Q4 |
| Severe path with the effects learned without 2020 Q2 to 2021 Q4 | 5.1% | reports/stress_test.json `without_covid_quarters` 5.13 |
