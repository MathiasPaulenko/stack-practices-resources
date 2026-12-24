WITH lagged AS (
  SELECT
    month,
    revenue,
    LAG(revenue, 12) OVER (ORDER BY month) AS twelve_rows_back
  FROM monthly_revenue
)
SELECT month, revenue, twelve_rows_back
FROM lagged
WHERE month IN ('2026-06-01', '2026-07-01')
ORDER BY month;
