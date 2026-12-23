-- Loans open at the end of each quarter and what happened to them in the next quarter.
-- Uses the ecl_loans table made by sql/loan_years.sql. A quarter is a whole number,
-- year * 4 + (0 to 3), so 2025 Q4 is 8103.
CREATE OR REPLACE TABLE dated AS
SELECT
    amount, term_months, (revolver = 'Y')::INT AS revolver,
    COALESCE(NULLIF(rate, 0), 7) / 1200                   AS monthly_rate,
    LEAST(loss_amount, amount)                            AS loss_amount,
    start_date,
    YEAR(start_date) * 4 + QUARTER(start_date) - 1        AS start_q,
    YEAR(end_date) * 4 + QUARTER(end_date) - 1            AS end_q,
    COALESCE(loss_date = end_date, FALSE)                 AS lost
FROM ecl_loans
WHERE end_date > start_date;

-- One row per quarter and kind of loan. Amounts are in dollars at approval. `balance` is
-- what would be owed that day if every payment had been made on time.
CREATE OR REPLACE TABLE quarter_cells AS
WITH open_loans AS (
    SELECT
        q, amount, revolver, loss_amount, term_months, monthly_rate,
        CASE WHEN term_months <= 60 THEN 1 WHEN term_months <= 84 THEN 2
             WHEN term_months <= 120 THEN 3 ELSE 4 END    AS term,
        q - start_q                                       AS age,
        CEIL(term_months / 3)::INT - (q - start_q)        AS left_q,
        3 * (q - start_q) + 1                             AS paid_months,
        lost AND end_q = q + 1                            AS lost_next,
        NOT lost AND end_q = q + 1                        AS paid_next
    FROM dated, RANGE({first}, {last} + 1) r(q)
    WHERE start_q <= q AND end_q > q
)
SELECT
    q, LEAST(age, {max_age})::INT AS age, term, revolver,
    LEAST(GREATEST(left_q, 0), 104)::INT AS left_q,
    COUNT(*)                                              AS loans,
    SUM(amount)                                           AS amount,
    SUM(CASE WHEN paid_months >= term_months THEN 0
             WHEN revolver = 1 THEN amount
             ELSE amount * (POWER(1 + monthly_rate, term_months) - POWER(1 + monthly_rate, paid_months))
                         / (POWER(1 + monthly_rate, term_months) - 1) END) AS balance,
    SUM(lost_next::INT)                                   AS lost,
    SUM(paid_next::INT)                                   AS paid,
    SUM(CASE WHEN lost_next THEN amount ELSE 0 END)       AS amount_lost,
    SUM(CASE WHEN paid_next THEN amount ELSE 0 END)       AS amount_paid,
    SUM(CASE WHEN lost_next THEN loss_amount ELSE 0 END)  AS loss
FROM open_loans
GROUP BY ALL;

-- What the loans open in each quarter went on to lose, by quarters since then.
CREATE OR REPLACE TABLE later_losses AS
SELECT q, end_q - q AS ahead, SUM(loss_amount) AS loss
FROM dated, RANGE({first}, {last} + 1) r(q)
WHERE start_q <= q AND end_q > q AND lost AND end_q - q <= {horizon}
GROUP BY ALL
