-- One row per loan with the dates that decide what was known when.
-- {files} is filled in by src/expected_loss.py with the downloaded CSV paths.
CREATE OR REPLACE TABLE ecl_loans AS
WITH raw AS (
    SELECT
        TRY_CAST(FirstDisbursementDate AS DATE)           AS start_date,
        TRY_CAST(PaidInFullDate AS DATE)                  AS paid_date,
        TRY_CAST(ChargeOffDate AS DATE)                   AS loss_date,
        TRY_CAST(GrossApproval AS DOUBLE)                 AS amount,
        TRY_CAST(TermInMonths AS DOUBLE)                  AS term_months,
        TRY_CAST(InitialInterestRate AS DOUBLE)           AS rate,
        COALESCE(TRY_CAST(GrossChargeOffAmount AS DOUBLE), 0) AS loss_amount,
        TRIM(LoanStatus)                                  AS status,
        COALESCE(TRIM(RevolverStatus), 'N')               AS revolver,
        TRY_CAST(ApprovalFY AS INTEGER)                   AS approval_year,
        LEFT(NaicsCode, 2)                                AS naics2
    FROM read_csv({files}, header = true, all_varchar = true)
)
SELECT
    start_date, paid_date, loss_date, amount, term_months, rate, loss_amount,
    revolver, approval_year, naics2,
    LEAST(COALESCE(paid_date, DATE '9999-01-01'), COALESCE(loss_date, DATE '9999-01-01')) AS end_date
FROM raw
WHERE status IN ('P I F', 'CHGOFF', 'EXEMPT')
  AND start_date IS NOT NULL AND amount > 0 AND term_months > 0;

-- One row per loan and reporting date (30 September): open that day, and what happened
-- in the 12 months after it. Nothing here looks past those 12 months.
CREATE OR REPLACE TABLE loan_years AS
SELECT
    y                                                     AS report_year,
    l.amount, l.term_months, l.rate, l.revolver, l.approval_year, l.naics2,
    DATEDIFF('month', l.start_date, MAKE_DATE(y, 9, 30))  AS age_months,
    COALESCE(l.loss_date = l.end_date AND l.end_date <= MAKE_DATE(y + 1, 9, 30), FALSE)::INT AS lost,
    COALESCE(l.paid_date = l.end_date AND l.end_date <= MAKE_DATE(y + 1, 9, 30)
        AND l.loss_date IS DISTINCT FROM l.end_date, FALSE)::INT AS paid,
    CASE WHEN l.loss_date <= MAKE_DATE(y + 1, 9, 30) AND l.loss_date = l.end_date
         THEN LEAST(l.loss_amount, l.amount) ELSE 0 END   AS loss
FROM ecl_loans l, RANGE(2003, 2027) r(y)
WHERE l.start_date <= MAKE_DATE(y, 9, 30) AND l.end_date > MAKE_DATE(y, 9, 30);
