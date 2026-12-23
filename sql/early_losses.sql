-- Every loan first paid out from 2010 to 2019, and whether it was written off within three
-- years. All of them have at least six years of history, so loans still open count too.
-- Uses ecl_loans (sql/loan_years.sql) and loans_grouped (sql/mart.sql, for sector names).
WITH names AS (SELECT DISTINCT naics2, sector FROM loans_grouped)
SELECT
    CASE WHEN l.term_months <= 84 THEN '1 Up to 7 years'
         WHEN l.term_months <= 120 THEN '2 7 to 10 years'
         ELSE '3 Over 10 years' END                       AS term_band,
    CASE WHEN l.amount < 50000 THEN '1 Under 50K'
         WHEN l.amount < 150000 THEN '2 50K to 150K'
         WHEN l.amount < 350000 THEN '3 150K to 350K'
         WHEN l.amount < 1000000 THEN '4 350K to 1M'
         ELSE '5 Over 1M' END                             AS size_band,
    COALESCE(n.sector, 'Other')                           AS sector,
    COUNT(*)                                              AS loans,
    SUM(COALESCE(l.loss_date = l.end_date
        AND l.loss_date < l.start_date + INTERVAL 36 MONTH, FALSE)::INT)::INT AS written_off
FROM ecl_loans l LEFT JOIN names n ON n.naics2 IS NOT DISTINCT FROM l.naics2
WHERE l.start_date BETWEEN DATE '2010-01-01' AND DATE '2019-12-31'
GROUP BY ALL ORDER BY ALL
