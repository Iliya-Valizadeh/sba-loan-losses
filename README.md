# Which small business loans lose the most money?

I used the public record of US government backed small business loans (the SBA 7(a) program) to find where lenders lose money. A bank or a risk team could use the same answer to decide which loans need a closer look.

Interactive page with a state map: https://iliya-valizadeh.github.io/sba-loan-losses/

Tableau Public version: https://public.tableau.com/views/SmallBusinessLoanLosses/Dashboard1

## What I found

I looked at 432,275 loans approved from 2010 to 2019 that ended in one of two ways: paid back in full, or written off as a loss. Together they lent $149.1 billion and lost $5.4 billion, which is 3.6 cents per dollar. These are gross losses. They are before any money recovered afterwards and before the government guarantee that covers part of each loan, so they are not what a lender finally loses.

![Loss by loan length and size](outputs/chart_loss_by_term_and_size.png)

- Loan length matters most. Loans of 7 years or less lost 9.5 cents per dollar. Loans over 10 years lost 1.3 cents. That is about seven times more. I tested the idea that long loans are mostly for property. The data does not support it as the whole story (see the questions below).
- To show how much these rates would move with a different mix of loans, I put 95 percent intervals on them (1,000 bootstrap resamples of the loans). Overall: 3.5 to 3.7 cents. Up to 7 years: 9.2 to 9.7 cents. Over 10 years: 1.2 to 1.4 cents. The gap between short and long is 8.2 cents, with an interval of 7.9 to 8.4 cents. The intervals are narrow and the gap is far from zero. They only cover loan-to-loan noise, not the open loans or the missing recoveries described below. Run `python src/loss_intervals.py`.
- Smaller loans lose more. Loans under $50,000 lost 6.8 cents per dollar. Loans over $1 million lost 2.5 cents.
- Construction is the riskiest sector at 5.7 cents per dollar. Arts and recreation is next at 5.5 cents.
- Restaurants and hotels sit near the middle at 3.6 cents, even though they borrowed the most money of any sector ($26.9 billion).

The full tables are in the `outputs` folder, one file per view: sector, size, length, state and year.

## What I did not do

- Young loans are left out of the main view. A loan approved in 2023 has not had time to go wrong yet, so its loss rate looks different for reasons unrelated to risk. The year file shows them, but the main numbers use 2010 to 2019 only.
- Loans still open or cancelled are not counted. About 46,700 loans from 2010 to 2019 are still open, and I did not guess how they will end. If every one of them ended fine, the overall rate would fall from 3.6 to 3.0 cents, so 3.6 is the higher end.
- There is no prediction model. This describes what happened, not a score for a new loan.
- Losses are before any money recovered afterwards. The data gives the amount charged off, not what was later collected.
- The page linked above is a static summary. It does not predict which new loan will fail.

## Three questions a bank reviewer would ask

A risk reviewer read this and raised three objections. Here is what the data says. Tables: `outputs/risk_open_loans.csv`, `outputs/risk_term_controls.csv`, `outputs/risk_lender_share.csv`. Code: `src/risk_objections.py`.

### 1. About 46,700 loans are still open. Does that change the answer?

Long loans approved in 2018 and 2019 have had less time to fail, and the open-loan bounds below are the check for that. It changes the size of the loss rate, not the ranking. I gave the open loans two fates. In the first, every open loan ends with no loss. That is the lowest the rate can be. In the second, open loans go bad at the rate of closed loans of the same length band and approval year.

| Loans | Closed loans only | All open end fine | Open follow closed rate |
|---|---|---|---|
| All 2010 to 2019 | 3.6 cents | 3.0 cents | 3.4 cents |
| Up to 7 years | 9.5 cents | 9.0 cents | 9.6 cents |
| Over 10 years | 1.3 cents | 1.0 cent | 1.2 cents |

Short loans lose about 9 times more than long loans in the first case and 7.7 times more in the second. Before, it was 7.3 times. Most open loans are long ones (25,433 over 10 years, 3,076 up to 7 years), so the long-loan rate is the one that moves most. The middle case is a guess that open loans behave like closed ones. Open loans may be the slow ones, so it is not a bound.

### 2. Why do short loans lose more? Is it just property?

The data has no field for what the loan was spent on, so I cannot test "long loans are for property" directly. I checked what I could.

- Size. Inside every size band, loans up to 7 years lose more than loans over 10 years. In the band over 350K to 1M the gap is 12.3 cents against 1.4 cents. Under $50,000 it is 6.9 against 4.1, but only 1,395 long loans are in that cell.
- Sector. In construction, restaurants and hotels, retail, professional services and health care, short loans lose 7.1 to 15.3 cents. Long loans lose 0.7 to 1.6 cents.
- Real estate. Only 4.1 percent of long loans are to real estate firms, and that is the borrower's industry, not the loan's purpose.
- Collateral. The data has a yes or no flag, not a value. Yes is on 91 percent of long loans and 63 percent of short ones. Short loans lose about the same with it (9.5 cents) and without it (9.2 cents). Long loans lose 1.3 and 1.5 cents.
- Same mix. If short and long loans had the same mix of size band and sector, they would lose 14.6 and 1.4 cents. The gap does not come from mix.
- Revolving lines. 52 percent of short loans are revolving credit lines and almost no long loans are. Short loans that are not revolving lose 12.7 cents.

So the term gap is not a size or sector effect, and the collateral flag does not explain it. What the data cannot show is the reason. It has no loan purpose, no collateral value, no credit score and no interest rate. Longer loans may simply go to stronger borrowers who qualify for long terms.

### 3. These are gross losses. What does the lender lose?

The data gives the gross charge-off. The SBA guarantees part of each loan, 74 percent on average here. My estimate of the lender's share is the charge-off times one minus the guaranteed share, loan by loan. It ignores money recovered later and how the guarantee is paid in practice. Treat it as a rough size, not an accounting figure.

| Group | Gross loss per dollar | Lender share, estimated |
|---|---|---|
| All loans | 3.6 cents ($5.4 billion) | 0.9 cents ($1.4 billion) |
| Up to 7 years | 9.5 cents | 2.8 cents |
| Over 10 years | 1.3 cents | 0.3 cents |
| Under $50,000 | 6.8 cents | 3.0 cents |
| Over $1 million | 2.5 cents | 0.6 cents |

The guarantee covers less of small and short loans (54 percent under $50,000, 67 percent up to 7 years), so the lender keeps more of those losses. Short loans still lose about 9 times more than long ones for the lender, so the ranking holds.

## How it was built

1. Download the two public loan files (links below) into `data/raw`.
2. `sql/mart.sql` cleans the loans, groups them by sector, size and length, and keeps only loans with a known ending.
3. `src/pipeline.py` runs the SQL in DuckDB and writes the summary files. It takes under ten seconds for 949,395 loans.
4. `src/dashboard.py` turns the summary files into one web page, `docs/index.html`, with Plotly.
5. Small tests check the loss rates, the open-loan bounds and the lender share on made up files where I know the right answer.
6. `src/delta_store.py` saves the cleaned loans as a Delta Lake table split by approval year, reads it back, and rebuilds the five summaries from that copy. Every group matches the DuckDB result exactly (949,395 loans, 17 files, see `outputs/delta_check.md`). It uses the delta-rs library, so it needs no Java.
7. `src/spark_pipeline.py` rebuilds the same five summaries with PySpark 3.5 in local mode. It reads the raw files into Spark, runs the same `sql/mart.sql` rules with Spark SQL and compares each group with DuckDB. All 949,395 loans and every loan count match. Rates differ by at most 0.0001, the last rounded digit (see `outputs/spark_check.md`). It needs Java 17 and runs on one laptop, not a cluster.

Run it:

```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python src\pipeline.py
.venv\Scripts\python src\dashboard.py
.venv\Scripts\python src\delta_store.py
.venv\Scripts\python -m pytest
```

The Spark check runs in its own environment with Java 17 installed: `pip install pyspark==3.5.3 pandas duckdb pytest`, then `python src\spark_pipeline.py`.

Data: the SBA 7(a) loan files for fiscal years 2010 to 2019 and 2020 to now, as of September 30, 2026, from [data.sba.gov](https://data.sba.gov/dataset/7a-504-foia). They are public domain.

## About me

I am Iliya Valizadeh, a third year Data Science student at York University. More of my work: [a credit scorecard](https://github.com/Iliya-Valizadeh/credit-risk-scorecard) and [a retail sales forecast](https://github.com/Iliya-Valizadeh/retail-demand-forecast).
