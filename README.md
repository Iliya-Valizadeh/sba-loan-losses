# Which small business loans lose the most money?

I used the public record of US government backed small business loans (the SBA 7(a) program) to find where lenders lose money. A bank or a risk team could use the same answer to decide which loans need a closer look.

Then I built the number a bank has to report: how much to set aside for losses that have not happened yet, under IFRS 9 and under the US rule, CECL. I tested it on ten years it had never seen. [Here is what held up and what did not.](#how-much-should-a-bank-set-aside)

Last, I ran the recession the Federal Reserve wrote for its 2026 bank stress test on it. [The severe path takes the losses from $1.8 billion to $5.9 billion.](#what-would-a-bad-recession-do)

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
- Everything above describes what happened. The only forecast is the one in the next section, and it covers the whole book. It is not a score for a new loan.
- Losses are before any money recovered afterwards. The data gives the amount charged off, not what was later collected.
- The page linked above is a static summary. It does not predict which new loan will fail.

## How much should a bank set aside?

Banks put money aside for loans that will go bad later. IFRS 9 is the rule Canadian banks follow. It asks for one year of expected loss on a healthy loan, and the loss over the whole life of a loan once its risk has clearly gone up. CECL is the US rule. It asks for the whole life of every loan.

I built both on 1,413,544 loans from 2000 to September 2026, so the 2008 crisis is in the data. These are the loans still open on September 30, 2026, $170.4 billion when they were approved:

| Rule | Set aside | Share of the approved amount |
|---|---|---|
| IFRS 9 | $1.5 billion | 0.87% |
| CECL | $9.1 billion | 5.32% |

Same loans and same model, and the US rule asks for about six times more.

- The clearest warning sign is a loan that is still open after its end date. In a normal year 13.4% of those were written off within 12 months, against 1.8% of the others. That is how a loan moves to the higher stage here (6,096 of 296,406 loans).
- The numbers mix three futures. Half the weight is on things going on as they are, 20% on a good stretch and 30% on 2008 to 2010 happening again. On its own the crisis case takes the IFRS 9 amount to $2.2 billion.

### Does it work? Half of it does

I set the model up on 2008 to 2015. Then I scored 2016 to 2025 once and changed nothing after.

![Real loss each year against the model and against last year's rate](outputs/chart_expected_loss.png)

- It knows which loans are risky. In each of the ten test years, a loan that was written off had a higher score than one that was not 73% to 81% of the time.
- It sets aside too much. The one-year forecast was 48.9% away from the real loss on average. Just repeating last year's loss rate was closer, at 33.6%. Over the ten years the model expected $10.1 billion and the real loss was $7.0 billion.
- Lifetime losses have the same problem, only bigger. For the books of 2016 to 2021 it expected about twice what was lost by September 2026.
- The model learned from the crisis years, and every test year turned out milder than it expected.

So the two amounts in the table are probably too high. With this model I would trust the order of the loans and take the level from recent years.

Unemployment did not help. Adding it made the setup years worse (48.0% away on average against 34.6%), so it is not in the model.

What a bank would still need: missed payments, the balance owed today, recoveries and discounting. The public file has none of them. The full list is in [docs/whats_weak.md](docs/whats_weak.md), and the equations are in [docs/methodology.md](docs/methodology.md). Code: `src/expected_loss.py` and `sql/loan_years.sql`.

## What would a bad recession do?

The Federal Reserve writes a recession every year and works out what large banks would lose in it. In 2026 that included the US arms of RBC, TD and BMO. I ran the same paths on business loans. In the severe one unemployment goes to 10%.

| | Baseline | Severe recession |
|---|---|---|
| Lost over nine quarters, business loans at all US banks, my model | 1.4% | 4.9% |
| The same for the 32 banks tested, from the Fed's own models | | 9.0% |
| Lost over nine quarters, the 294,734 loans open here at the end of 2025 | $1.8 billion | $5.9 billion |
| To set aside at the end of 2025 under IFRS 9 if this path comes | $1.4 billion | $3.1 billion |
| The same under CECL | $9.9 billion | $14.6 billion |

![Business loans written off at US banks since 1985 and on the two paths](outputs/chart_fed_paths.png)

My number is about half of the Fed's. The worst nine quarters since 1985 cost US banks 4.4% of these loans, and a model that learns from that history lands close to it. The Fed's models go well past anything since 1985. I checked if Covid was hiding a stronger effect. Without those quarters I get 5.1%.

### Three versions failed first

I wrote [the plan](docs/stress_test_plan.md) before I ran the model and added each failure to it.

1. The loan file could not teach it. Write-offs there are booked in batches that do not follow recessions. Adding unemployment made the nine-quarter forecast worse, 53.2% off against 49.1% without it.
2. So I used the write-off rate of all US banks since 1985. The version that won on 1994 to 2004 multiplied losses as things got worse. Started in June 2007 it said banks would lose 195% of their loans. They lost 3.0%.
3. I capped it and tried five loan types it had not seen. It still broke on commercial real estate.

The version in the table adds to the bank loss rate instead of multiplying it, so it cannot run away like that. From 2007 to 2023 it was closer than assuming no change on all six loan types. That is not proof, because I picked it after seeing those years. So I put it to a public test. Its [forecast for the last quarter of 2026](reports/public_forecasts/README.md) went up on December 22, before the Fed released the real number. Around Covid it was worse on five of the six.

It also starts too low. The loans here lost $692 million in the first three quarters of 2026 and the baseline said $541 million.

R redoes the bank model and the odds of an early write-off on every push. All 45 numbers have to match Python. SAS redid the same 45 and every one matched (see `outputs/sas_check.md`).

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
7. `src/expected_loss.py` follows every loan year by year from 2003, fits two logistic models (written off, paid off) on finished years only, and adds up the expected loss for one year and for life.
8. `src/spark_pipeline.py` rebuilds the same five summaries with PySpark 3.5 in local mode. It reads the raw files into Spark, runs the same `sql/mart.sql` rules with Spark SQL and compares each group with DuckDB. All 949,395 loans and every loan count match. Rates differ by at most 0.0001, the last rounded digit (see `outputs/spark_check.md`). It needs Java 17 and runs on one laptop, not a cluster.
9. `src/hadoop_check.py` runs that Spark job on Hadoop. The raw files sit on HDFS and YARN runs the job. All 97 groups match DuckDB in the same way (see `outputs/hadoop_check.md`). It is one GitHub machine, so it proves the job works there and says nothing about speed.

Run it:

```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python src\pipeline.py
.venv\Scripts\python src\dashboard.py
.venv\Scripts\python src\delta_store.py
.venv\Scripts\python src\expected_loss.py --test
.venv\Scripts\python -m pytest
```

The Spark check runs in its own environment with Java 17 installed: `pip install pyspark==3.5.3 pandas duckdb pytest`, then `python src\spark_pipeline.py`.

Data: the SBA 7(a) loan files for fiscal years 2010 to 2019 and 2020 to now, as of September 30, 2026, from [data.sba.gov](https://data.sba.gov/dataset/7a-504-foia). They are public domain. The expected loss model also needs the file for 2000 to 2009 in `data/raw/fy2000s` and the US unemployment rate from [FRED](https://fred.stlouisfed.org/series/UNRATE) saved as `data/raw/macro/unrate.csv`.

## About me

I am Iliya Valizadeh, a third year Data Science student at York University. More of my work: [a credit scorecard](https://github.com/Iliya-Valizadeh/credit-risk-scorecard) and [a retail sales forecast](https://github.com/Iliya-Valizadeh/retail-demand-forecast).
