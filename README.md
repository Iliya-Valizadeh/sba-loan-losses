# Which small business loans lose the most money?

I used the public record of US government backed small business loans (the SBA 7(a) program) to find where lenders lose money. A bank or a risk team could use the same answer to decide which loans need a closer look.

## What I found

I looked at 432,275 loans approved from 2010 to 2019 that ended in one of two ways: paid back in full, or written off as a loss. Together they lent $149.1 billion and lost $5.4 billion, which is 3.6 cents per dollar.

![Loss by loan length and size](outputs/chart_loss_by_term_and_size.png)

- **Loan length matters most.** Loans of 7 years or less lost 9.5 cents per dollar. Loans over 10 years lost 1.3 cents. That is about seven times more.
- **Smaller loans lose more.** Loans under $50,000 lost 6.8 cents per dollar. Loans over $1 million lost 2.5 cents.
- **Construction is the riskiest sector** at 5.7 cents per dollar. Arts and recreation is next at 5.5 cents.
- **Restaurants and hotels sit near the middle** at 3.6 cents, even though they borrowed the most money of any sector ($26.9 billion).

The full tables are in the `outputs` folder, one file per view: sector, size, length, state and year.

## What I did not do

- **Young loans are left out of the main view.** A loan approved in 2023 has not had time to go wrong yet, so its loss rate looks different for reasons unrelated to risk. The year file shows them, but the main numbers use 2010 to 2019 only.
- **Loans still open or cancelled are not counted.** About 46,700 loans from 2010 to 2019 are still open. I did not guess how they will end.
- **No prediction model.** This is a description of what happened, not a score for a new loan.
- **Losses are before any money recovered afterwards.** The data gives the amount charged off, not what was later collected.
- **The loan dashboard is not built yet.** The CSV files are ready to load into Tableau Public.

## How it was built

1. Download the two public loan files (links below) into `data/raw`.
2. `sql/mart.sql` cleans the loans, groups them by sector, size and length, and keeps only loans with a known ending.
3. `src/pipeline.py` runs the SQL in DuckDB and writes the summary files. It takes about ten seconds for 949,395 loans.
4. A small test checks the loss rates on a made up file where I know the right answer.

Run it:

```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python src\pipeline.py
.venv\Scripts\python -m pytest
```

Data: the SBA 7(a) loan files for fiscal years 2010 to 2019 and 2020 to now, as of September 30, 2026, from [data.sba.gov](https://data.sba.gov/dataset/7a-504-foia). They are public domain.

## About me

I am Iliya Valizadeh, a third year Data Science student at York University. More of my work: [a credit scorecard](https://github.com/Iliya-Valizadeh/credit-risk-scorecard) and [a retail sales forecast](https://github.com/Iliya-Valizadeh/retail-demand-forecast).
