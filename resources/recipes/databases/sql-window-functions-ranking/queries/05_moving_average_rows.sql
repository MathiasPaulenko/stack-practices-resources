SELECT
  entry_id,
  sale_date,
  amount,
  ROUND(
    AVG(amount) OVER (
      ORDER BY sale_date, entry_id
      ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ),
    2
  ) AS moving_avg_last_3_rows
FROM revenue_entries
ORDER BY sale_date, entry_id;
