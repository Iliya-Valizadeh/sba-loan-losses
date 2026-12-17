-- Clean loan table. One row per SBA 7(a) loan, only the columns we use.
-- {files} is filled in by src/pipeline.py with the downloaded CSV paths.
CREATE OR REPLACE TABLE loans AS
SELECT
    LocationID                                         AS loan_id,
    CAST(ApprovalFY AS INTEGER)                        AS approval_year,
    CAST(GrossApproval AS DOUBLE)                      AS amount,
    CAST(TermInMonths AS INTEGER)                      AS term_months,
    BorrState                                          AS state,
    LEFT(NaicsCode, 2)                                 AS naics2,
    CASE TRIM(LoanStatus)
        WHEN 'P I F'  THEN 'paid_in_full'
        WHEN 'CHGOFF' THEN 'charged_off'
        WHEN 'CANCLD' THEN 'cancelled'
        WHEN 'COMMIT' THEN 'not_disbursed'
        ELSE 'still_open'
    END                                                AS outcome,
    COALESCE(CAST(GrossChargeOffAmount AS DOUBLE), 0)  AS charged_off_amount
FROM read_csv({files}, header = true, all_varchar = true)
WHERE GrossApproval IS NOT NULL
  AND TRY_CAST(GrossApproval AS DOUBLE) > 0;

-- Add plain-English groups used by every summary.
CREATE OR REPLACE TABLE loans_grouped AS
SELECT
    *,
    CASE naics2
        WHEN '11' THEN 'Farming and fishing'
        WHEN '21' THEN 'Mining and oil'
        WHEN '22' THEN 'Utilities'
        WHEN '23' THEN 'Construction'
        WHEN '31' THEN 'Manufacturing' WHEN '32' THEN 'Manufacturing' WHEN '33' THEN 'Manufacturing'
        WHEN '42' THEN 'Wholesale'
        WHEN '44' THEN 'Retail' WHEN '45' THEN 'Retail'
        WHEN '48' THEN 'Transport and storage' WHEN '49' THEN 'Transport and storage'
        WHEN '51' THEN 'Information and media'
        WHEN '52' THEN 'Finance and insurance'
        WHEN '53' THEN 'Real estate and rental'
        WHEN '54' THEN 'Professional services'
        WHEN '56' THEN 'Admin and cleaning services'
        WHEN '61' THEN 'Education'
        WHEN '62' THEN 'Health care'
        WHEN '71' THEN 'Arts and recreation'
        WHEN '72' THEN 'Restaurants and hotels'
        WHEN '81' THEN 'Other services'
        ELSE 'Other'
    END AS sector,
    CASE
        WHEN amount < 50000    THEN '1 Under 50K'
        WHEN amount < 150000   THEN '2 50K to 150K'
        WHEN amount < 350000   THEN '3 150K to 350K'
        WHEN amount < 1000000  THEN '4 350K to 1M'
        ELSE                        '5 Over 1M'
    END AS size_band,
    CASE
        WHEN term_months <= 84  THEN '1 Up to 7 years'
        WHEN term_months <= 120 THEN '2 7 to 10 years'
        ELSE                         '3 Over 10 years'
    END AS term_band
FROM loans;

-- Only loans with a known end result can be scored as good or bad.
CREATE OR REPLACE TABLE resolved AS
SELECT * FROM loans_grouped WHERE outcome IN ('paid_in_full', 'charged_off');
