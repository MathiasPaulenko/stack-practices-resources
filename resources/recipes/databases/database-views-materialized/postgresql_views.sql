-- PostgreSQL extract from the measured database-views lab.
-- Assumes the lab tables orders(order_id, customer_id, status, created_at, total)
-- and order_items(order_id, line_no, product_id, quantity, unit_price).

CREATE OR REPLACE VIEW daily_revenue_report AS
SELECT date_trunc('day', o.created_at)::date AS day,
       COUNT(DISTINCT o.order_id) AS completed_orders,
       SUM(oi.quantity * oi.unit_price) AS revenue
FROM orders o
JOIN order_items oi ON oi.order_id = o.order_id
WHERE o.status = 'completed'
GROUP BY 1;

CREATE MATERIALIZED VIEW daily_revenue_mat AS
SELECT date_trunc('day', o.created_at)::date AS day,
       COUNT(DISTINCT o.order_id) AS completed_orders,
       SUM(oi.quantity * oi.unit_price) AS revenue
FROM orders o
JOIN order_items oi ON oi.order_id = o.order_id
WHERE o.status = 'completed'
GROUP BY 1
WITH DATA;

-- Required for REFRESH ... CONCURRENTLY: column-only, unique, no WHERE clause.
CREATE UNIQUE INDEX daily_revenue_mat_day_key
ON daily_revenue_mat (day);

CREATE TABLE IF NOT EXISTS materialized_view_refresh_log (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    view_name text NOT NULL,
    started_at timestamptz NOT NULL,
    finished_at timestamptz,
    status text NOT NULL,
    duration_ms integer,
    error text
);

-- Manual operations:
REFRESH MATERIALIZED VIEW daily_revenue_mat;                 -- blocks readers
REFRESH MATERIALIZED VIEW CONCURRENTLY daily_revenue_mat;    -- keeps readers online
ANALYZE daily_revenue_mat;
