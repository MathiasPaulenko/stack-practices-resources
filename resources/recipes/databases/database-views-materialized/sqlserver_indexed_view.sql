-- SQL Server indexed-view extract from the measured lab.
-- Assumes dbo.orders(order_id, customer_id, status, created_at, total)
-- and dbo.order_items(order_id, line_no, product_id, quantity, unit_price).

SET ANSI_NULLS ON;
SET ANSI_PADDING ON;
SET ANSI_WARNINGS ON;
SET ARITHABORT ON;
SET CONCAT_NULL_YIELDS_NULL ON;
SET QUOTED_IDENTIFIER ON;
SET NUMERIC_ROUNDABORT OFF;
GO

-- COUNT(DISTINCT ...) cannot be indexed. The measured indexed view therefore
-- exposes item_rows; use COUNT_BIG(*) in every grouped indexed view.
CREATE VIEW dbo.DailyRevenueIndexed
WITH SCHEMABINDING
AS
SELECT CAST(o.created_at AS date) AS day,
       COUNT_BIG(*) AS item_rows,
       SUM(oi.quantity * oi.unit_price) AS revenue
FROM dbo.orders o
JOIN dbo.order_items oi ON oi.order_id = o.order_id
WHERE o.status = 'completed'
GROUP BY CAST(o.created_at AS date);
GO

CREATE UNIQUE CLUSTERED INDEX IX_DailyRevenueIndexed_Day
ON dbo.DailyRevenueIndexed(day);
GO

-- NOEXPAND forces the indexed view when the view is referenced.
-- Automatic indexed-view matching depends on edition and environment.
SELECT day, item_rows, revenue
FROM dbo.DailyRevenueIndexed WITH (NOEXPAND)
ORDER BY day;
GO
