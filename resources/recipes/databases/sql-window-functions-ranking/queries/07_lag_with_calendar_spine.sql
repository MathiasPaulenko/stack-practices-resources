WITH lagged AS (
  SELECT
    c.month,
    m.revenue,
    LAG(m.revenue, 12) OVER (ORDER BY c.month) AS revenue_same_month_last_year
  FROM calendar_months c
  LEFT JOIN monthly_revenue m ON m.month = c.month
)
SELECT month, revenue, revenue_same_month_last_year
FROM lagged
WHERE month IN ('2026-06-01', '2026-07-01')
ORDER BY month;
