-- MySQL/MariaDB extract from the measured lab.
-- Default strategy: rebuild into a shadow table, then swap atomically.

CREATE TABLE IF NOT EXISTS daily_revenue_summary (
    day DATE PRIMARY KEY,
    completed_orders INT NOT NULL,
    revenue DECIMAL(18,2) NOT NULL,
    refreshed_at TIMESTAMP NOT NULL
) ENGINE=InnoDB;

DROP TABLE IF EXISTS daily_revenue_summary_new;
CREATE TABLE daily_revenue_summary_new LIKE daily_revenue_summary;

INSERT INTO daily_revenue_summary_new (day, completed_orders, revenue, refreshed_at)
SELECT DATE(o.created_at), COUNT(DISTINCT o.order_id), SUM(oi.quantity * oi.unit_price), UTC_TIMESTAMP()
FROM orders o
JOIN order_items oi ON oi.order_id = o.order_id
WHERE o.status = 'completed'
GROUP BY DATE(o.created_at);

RENAME TABLE
    daily_revenue_summary TO daily_revenue_summary_old,
    daily_revenue_summary_new TO daily_revenue_summary;

DROP TABLE daily_revenue_summary_old;

-- Optional trigger-maintained additive aggregate. This only fits metrics that
-- can be incremented/decremented safely; it does not reproduce the joined
-- COUNT(DISTINCT ...) report used in the lab.
CREATE TABLE IF NOT EXISTS daily_order_totals (
    day DATE PRIMARY KEY,
    orders_count INT NOT NULL DEFAULT 0,
    revenue DECIMAL(18,2) NOT NULL DEFAULT 0
) ENGINE=InnoDB;

CREATE TRIGGER trg_orders_after_insert
AFTER INSERT ON orders
FOR EACH ROW
INSERT INTO daily_order_totals (day, orders_count, revenue)
VALUES (DATE(NEW.created_at), 1, NEW.total)
ON DUPLICATE KEY UPDATE
    orders_count = orders_count + 1,
    revenue = revenue + NEW.total;
