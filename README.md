# Which small business loans lose the most money?

I used the public record of US government backed small business loans (the SBA 7(a) program) to find where lenders lose money. A bank or a risk team could use the same answer to decide which loans need a closer look.

Interactive page with a state map: https://iliya-valizadeh.github.io/sba-loan-losses/

Tableau Public version: https://public.tableau.com/views/SmallBusinessLoanLosses/Dashboard1

## What I found

I looked at 432,275 loans approved from 2010 to 2019 that ended in one of two ways: paid back in full, or written off as a loss. Together they lent $149.1 billion and lost $5.4 billion, which is 3.6 cents per dollar. These are gross losses. They are before any money recovered afterwards and before the government guarantee that covers part of each loan, so they are not what a lender finally loses.

![Loss by loan length and size](outputs/chart_loss_by_term_and_size.png)

- Loan length matters most. Loans of 7 years or less lost 9.5 cents per dollar. Loans over 10 years lost 1.3 cents. That is about seven times more. Longer loans are often for buying property, which gives the lender something to sell, so length is probably not the whole story.
- Smaller loans lose more. Loans under $50,000 lost 6.8 cents per dollar. Loans over $1 million lost 2.5 cents.
- Construction is the riskiest sector at 5.7 cents per dollar. Arts and recreation is next at 5.5 cents.
- Restaurants and hotels sit near the middle at 3.6 cents, even though they borrowed the most money of any sector ($26.9 billion).

The full tables are in the `outputs` folder, one file per view: sector, size, length, state and year.

## What I did not do

- Young loans are left out of the main view. A loan approved in 2023 has not had time to go wrong yet, so its loss rate looks different for reasons unrelated to risk. The year file shows them, but the main numbers use 2010 to 2019 only.
- Loans still open or cancelled are not counted. About 46,700 loans from 2010 to 2019 are still open, and I did not guess how they will end. If every one of them ended fine, the overall rate would fall from 3.6 to 3.0 cents, so 3.6 is the higher end.
- There is no prediction model. This describes what happened, not a score for a new loan.
- Losses are before any money recovered afterwards. The data gives the amount charged off, not what was later collected.
- The page below is a static summary. It does not predict which new loan will fail.

## How it was built

1. Download the two public loan files (links below) into `data/raw`.
2. `sql/mart.sql` cleans the loans, groups them by sector, size and length, and keeps only loans with a known ending.
3. `src/pipeline.py` runs the SQL in DuckDB and writes the summary files. It takes under ten seconds for 949,395 loans.
4. `src/dashboard.py` turns the summary files into one web page, `docs/index.html`, with Plotly.
5. A small test checks the loss rates on a made up file where I know the right answer.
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
