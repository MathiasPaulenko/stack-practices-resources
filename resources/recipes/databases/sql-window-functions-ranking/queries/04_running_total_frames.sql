SELECT
  entry_id,
  sale_date,
  amount,
  SUM(amount) OVER (
    ORDER BY sale_date
  ) AS default_frame_total,
  SUM(amount) OVER (
    ORDER BY sale_date, entry_id
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
  ) AS row_frame_total
FROM revenue_entries
ORDER BY sale_date, entry_id;
