import json
import threading
import time
from pathlib import Path

import pymysql

OUT = Path(__file__).resolve().parents[1] / "results"
OUT.mkdir(exist_ok=True)
ORDER_COUNT = 500_000

CONN = dict(
    host="localhost",
    port=53306,
    user="root",
    password="rootpass",
    database="labdb",
    autocommit=True,
    charset="utf8mb4",
)


def now_ms():
    return time.perf_counter() * 1000


def connect(retries=60):
    last = None
    for _ in range(retries):
        try:
            return pymysql.connect(**CONN)
        except Exception as exc:
            last = exc
            time.sleep(2)
    raise last


def scalar(cur, sql, params=None):
    cur.execute(sql, params or ())
    row = cur.fetchone()
    return row[0] if row else None


def insert_order_only_batch(cur, count, day_start=240):
    started = now_ms()
    cur.execute(
        """
        INSERT INTO orders (customer_id, status, created_at, total)
        SELECT
            (n % 5000) + 1,
            'completed',
            DATE_ADD(TIMESTAMP('2026-01-01'), INTERVAL ({day_start} + (n % 20)) DAY),
            25 + (n % 150)
        FROM (
            SELECT ROW_NUMBER() OVER () AS n
            FROM (SELECT 0 d UNION ALL SELECT 1 UNION ALL SELECT 2 UNION ALL SELECT 3 UNION ALL SELECT 4
                  UNION ALL SELECT 5 UNION ALL SELECT 6 UNION ALL SELECT 7 UNION ALL SELECT 8 UNION ALL SELECT 9) a
            CROSS JOIN (SELECT 0 d UNION ALL SELECT 1 UNION ALL SELECT 2 UNION ALL SELECT 3 UNION ALL SELECT 4
                  UNION ALL SELECT 5 UNION ALL SELECT 6 UNION ALL SELECT 7 UNION ALL SELECT 8 UNION ALL SELECT 9) b
            CROSS JOIN (SELECT 0 d UNION ALL SELECT 1 UNION ALL SELECT 2 UNION ALL SELECT 3 UNION ALL SELECT 4
                  UNION ALL SELECT 5 UNION ALL SELECT 6 UNION ALL SELECT 7 UNION ALL SELECT 8 UNION ALL SELECT 9) c
            CROSS JOIN (SELECT 0 d UNION ALL SELECT 1 UNION ALL SELECT 2 UNION ALL SELECT 3 UNION ALL SELECT 4
                  UNION ALL SELECT 5 UNION ALL SELECT 6 UNION ALL SELECT 7 UNION ALL SELECT 8 UNION ALL SELECT 9) d4
            LIMIT {count}
        ) seq
        """.format(day_start=day_start, count=count),
    )
    return now_ms() - started


def measure_query(cur, sql):
    started = now_ms()
    cur.execute(sql)
    cur.fetchall()
    return now_ms() - started


def rebuild_summary(cur, with_readers=False):
    samples = []
    stop = threading.Event()

    def reader():
        rconn = pymysql.connect(**CONN)
        try:
            with rconn.cursor() as rcur:
                t0 = time.perf_counter()
                while not stop.is_set():
                    started = time.perf_counter()
                    try:
                        rcur.execute("SELECT COUNT(*) FROM daily_revenue_summary")
                        rcur.fetchone()
                        error = None
                    except Exception as exc:
                        error = str(exc).strip()
                    samples.append({
                        "t_ms": round((time.perf_counter() - t0) * 1000, 2),
                        "read_ms": round((time.perf_counter() - started) * 1000, 2),
                        "error": error,
                    })
                    time.sleep(0.01)
        finally:
            rconn.close()

    thread = None
    if with_readers:
        thread = threading.Thread(target=reader)
        thread.start()
        time.sleep(0.15)

    started = now_ms()
    cur.execute("DROP TABLE IF EXISTS daily_revenue_summary_new")
    cur.execute("CREATE TABLE daily_revenue_summary_new LIKE daily_revenue_summary")
    cur.execute(
        """
        INSERT INTO daily_revenue_summary_new (day, completed_orders, revenue, refreshed_at)
        SELECT DATE(o.created_at), COUNT(DISTINCT o.order_id), SUM(oi.quantity * oi.unit_price), UTC_TIMESTAMP()
        FROM orders o
        JOIN order_items oi ON oi.order_id = o.order_id
        WHERE o.status = 'completed'
        GROUP BY DATE(o.created_at)
        """
    )
    populate_ms = now_ms() - started
    rename_started = now_ms()
    cur.execute(
        """
        RENAME TABLE
            daily_revenue_summary TO daily_revenue_summary_old,
            daily_revenue_summary_new TO daily_revenue_summary
        """
    )
    rename_ms = now_ms() - rename_started
    cur.execute("DROP TABLE daily_revenue_summary_old")
    total_ms = now_ms() - started

    if thread:
        time.sleep(0.3)
        stop.set()
        thread.join(timeout=5)
    return {
        "populate_ms": round(populate_ms, 2),
        "rename_ms": round(rename_ms, 2),
        "total_ms": round(total_ms, 2),
        "reader_samples": samples,
        "reader_max_ms": round(max((s["read_ms"] for s in samples), default=0), 2),
        "reader_errors": [s["error"] for s in samples if s["error"]],
    }


def main():
    conn = connect()
    cur = conn.cursor()
    result = {
        "engine": "MySQL",
        "image": "mysql:8.4",
        "dataset": {"orders": ORDER_COUNT, "order_items": ORDER_COUNT * 2},
        "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    cur.execute("SELECT VERSION()")
    result["version"] = cur.fetchone()[0]

    started = now_ms()
    cur.execute("DROP VIEW IF EXISTS daily_revenue_report")
    for table in ["daily_revenue_summary", "daily_revenue_summary_new", "daily_revenue_summary_old", "daily_order_totals", "order_items", "orders"]:
        cur.execute(f"DROP TABLE IF EXISTS {table}")
    cur.execute(
        """
        CREATE TABLE orders (
            order_id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
            customer_id INT NOT NULL,
            status VARCHAR(20) NOT NULL,
            created_at TIMESTAMP NOT NULL,
            total DECIMAL(12,2) NOT NULL,
            INDEX idx_orders_created_status (created_at, status)
        ) ENGINE=InnoDB
        """
    )
    cur.execute(
        """
        CREATE TABLE order_items (
            order_id BIGINT NOT NULL,
            line_no INT NOT NULL,
            product_id INT NOT NULL,
            quantity INT NOT NULL,
            unit_price DECIMAL(12,2) NOT NULL,
            PRIMARY KEY (order_id, line_no),
            INDEX idx_order_items_order (order_id)
        ) ENGINE=InnoDB
        """
    )
    cur.execute(
        """
        INSERT INTO orders (customer_id, status, created_at, total)
        SELECT
            (n % 5000) + 1,
            CASE WHEN n % 10 < 8 THEN 'completed' ELSE 'cancelled' END,
            DATE_ADD(TIMESTAMP('2026-01-01'), INTERVAL (n % 180) DAY) + INTERVAL (n % 86400) SECOND,
            10 + (n % 500)
        FROM (
            SELECT ROW_NUMBER() OVER () AS n
            FROM (SELECT 0 d UNION ALL SELECT 1 UNION ALL SELECT 2 UNION ALL SELECT 3 UNION ALL SELECT 4
                  UNION ALL SELECT 5 UNION ALL SELECT 6 UNION ALL SELECT 7 UNION ALL SELECT 8 UNION ALL SELECT 9) a
            CROSS JOIN (SELECT 0 d UNION ALL SELECT 1 UNION ALL SELECT 2 UNION ALL SELECT 3 UNION ALL SELECT 4
                  UNION ALL SELECT 5 UNION ALL SELECT 6 UNION ALL SELECT 7 UNION ALL SELECT 8 UNION ALL SELECT 9) b
            CROSS JOIN (SELECT 0 d UNION ALL SELECT 1 UNION ALL SELECT 2 UNION ALL SELECT 3 UNION ALL SELECT 4
                  UNION ALL SELECT 5 UNION ALL SELECT 6 UNION ALL SELECT 7 UNION ALL SELECT 8 UNION ALL SELECT 9) c
            CROSS JOIN (SELECT 0 d UNION ALL SELECT 1 UNION ALL SELECT 2 UNION ALL SELECT 3 UNION ALL SELECT 4
                  UNION ALL SELECT 5 UNION ALL SELECT 6 UNION ALL SELECT 7 UNION ALL SELECT 8 UNION ALL SELECT 9) d
            CROSS JOIN (SELECT 0 d UNION ALL SELECT 1 UNION ALL SELECT 2 UNION ALL SELECT 3 UNION ALL SELECT 4
                  UNION ALL SELECT 5 UNION ALL SELECT 6 UNION ALL SELECT 7 UNION ALL SELECT 8 UNION ALL SELECT 9) e
            CROSS JOIN (SELECT 0 d UNION ALL SELECT 1 UNION ALL SELECT 2 UNION ALL SELECT 3 UNION ALL SELECT 4
                  UNION ALL SELECT 5 UNION ALL SELECT 6 UNION ALL SELECT 7 UNION ALL SELECT 8 UNION ALL SELECT 9) f
            LIMIT {ORDER_COUNT}
        ) seq
        """.format(ORDER_COUNT=ORDER_COUNT),
    )
    cur.execute(
        """
        INSERT INTO order_items (order_id, line_no, product_id, quantity, unit_price)
        SELECT o.order_id, s.line_no, ((o.order_id + s.line_no) % 500) + 1,
               1 + (o.order_id % 3), 5 + ((o.order_id + s.line_no) % 100)
        FROM orders o
        CROSS JOIN (SELECT 1 AS line_no UNION ALL SELECT 2) s
        """
    )
    cur.execute("ANALYZE TABLE orders")
    cur.execute("ANALYZE TABLE order_items")
    result["seed_ms"] = round(now_ms() - started, 2)

    cur.execute(
        """
        CREATE VIEW daily_revenue_report AS
        SELECT DATE(o.created_at) AS day,
               COUNT(DISTINCT o.order_id) AS completed_orders,
               SUM(oi.quantity * oi.unit_price) AS revenue
        FROM orders o
        JOIN order_items oi ON oi.order_id = o.order_id
        WHERE o.status = 'completed'
        GROUP BY DATE(o.created_at)
        """
    )
    result["regular_view_ms"] = round(measure_query(cur, "SELECT * FROM daily_revenue_report"), 2)

    started = now_ms()
    cur.execute(
        """
        CREATE TABLE daily_revenue_summary (
            day DATE PRIMARY KEY,
            completed_orders INT NOT NULL,
            revenue DECIMAL(18,2) NOT NULL,
            refreshed_at TIMESTAMP NOT NULL
        ) ENGINE=InnoDB
        """
    )
    cur.execute(
        """
        INSERT INTO daily_revenue_summary (day, completed_orders, revenue, refreshed_at)
        SELECT DATE(o.created_at), COUNT(DISTINCT o.order_id), SUM(oi.quantity * oi.unit_price), UTC_TIMESTAMP()
        FROM orders o
        JOIN order_items oi ON oi.order_id = o.order_id
        WHERE o.status = 'completed'
        GROUP BY DATE(o.created_at)
        """
    )
    result["create_summary_ms"] = round(now_ms() - started, 2)
    result["summary_read_ms"] = round(measure_query(cur, "SELECT * FROM daily_revenue_summary ORDER BY day"), 2)

    cur.execute(
        """
        INSERT INTO orders (customer_id, status, created_at, total)
        VALUES (42, 'completed', TIMESTAMP('2026-07-01 10:00:00'), 123.45)
        """
    )
    special_order = cur.lastrowid
    cur.execute(
        "INSERT INTO order_items (order_id, line_no, product_id, quantity, unit_price) VALUES (%s, 1, 7, 3, 41.15)",
        (special_order,),
    )
    cur.execute("SELECT day, completed_orders, revenue FROM daily_revenue_report WHERE day = '2026-07-01'")
    view_row = cur.fetchall()
    cur.execute("SELECT day, completed_orders, revenue FROM daily_revenue_summary WHERE day = '2026-07-01'")
    before_row = cur.fetchall()
    result["staleness"] = {
        "regular_view_row": [str(x) for x in view_row[0]] if view_row else None,
        "summary_before_refresh_row": [str(x) for x in before_row[0]] if before_row else None,
    }

    result["atomic_rebuild"] = rebuild_summary(cur, with_readers=True)
    cur.execute("SELECT day, completed_orders, revenue FROM daily_revenue_summary WHERE day = '2026-07-01'")
    after_row = cur.fetchall()
    result["staleness"]["summary_after_refresh_row"] = [str(x) for x in after_row[0]] if after_row else None

    # Trigger-maintained additive aggregate. It is intentionally simpler than the joined report:
    # triggers can maintain SUM(total) per day, but not COUNT(DISTINCT order_id) across order_items.
    cur.execute(
        """
        CREATE TABLE daily_order_totals (
            day DATE PRIMARY KEY,
            orders_count INT NOT NULL DEFAULT 0,
            revenue DECIMAL(18,2) NOT NULL DEFAULT 0
        ) ENGINE=InnoDB
        """
    )
    result["trigger_insert_baseline_ms"] = round(insert_order_only_batch(cur, 5_000, 280), 2)
    cur.execute(
        """
        CREATE TRIGGER trg_orders_after_insert
        AFTER INSERT ON orders
        FOR EACH ROW
        INSERT INTO daily_order_totals (day, orders_count, revenue)
        VALUES (DATE(NEW.created_at), 1, NEW.total)
        ON DUPLICATE KEY UPDATE
            orders_count = orders_count + 1,
            revenue = revenue + NEW.total
        """
    )
    cur.execute(
        """
        CREATE TRIGGER trg_orders_after_delete
        AFTER DELETE ON orders
        FOR EACH ROW
        UPDATE daily_order_totals
        SET orders_count = orders_count - 1,
            revenue = revenue - OLD.total
        WHERE day = DATE(OLD.created_at)
        """
    )
    cur.execute(
        """
        CREATE TRIGGER trg_orders_after_update
        AFTER UPDATE ON orders
        FOR EACH ROW
        BEGIN
            UPDATE daily_order_totals
            SET orders_count = orders_count - 1,
                revenue = revenue - OLD.total
            WHERE day = DATE(OLD.created_at);
            INSERT INTO daily_order_totals (day, orders_count, revenue)
            VALUES (DATE(NEW.created_at), 1, NEW.total)
            ON DUPLICATE KEY UPDATE
                orders_count = orders_count + 1,
                revenue = revenue + NEW.total;
        END
        """
    )
    result["trigger_insert_with_trigger_ms"] = round(insert_order_only_batch(cur, 5_000, 300), 2)
    result["trigger_write_ratio"] = round(result["trigger_insert_with_trigger_ms"] / result["trigger_insert_baseline_ms"], 2)

    cur.execute("SELECT COUNT(*) FROM orders")
    result["final_orders_rows"] = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM daily_revenue_summary")
    result["summary_rows"] = cur.fetchone()[0]

    (OUT / "mysql-results.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    conn.close()
    print(json.dumps({k: result[k] for k in ["version", "seed_ms", "regular_view_ms", "create_summary_ms", "summary_read_ms", "trigger_write_ratio"]}, indent=2))


if __name__ == "__main__":
    main()
