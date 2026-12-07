import json
import threading
import time
from decimal import Decimal
from pathlib import Path

import psycopg

OUT = Path(__file__).resolve().parents[1] / "results"
OUT.mkdir(exist_ok=True)

DSN = "host=localhost port=55432 dbname=labdb user=lab password=labpass"
ORDER_COUNT = 500_000


def now_ms():
    return time.perf_counter() * 1000


def connect(retries=60):
    last = None
    for _ in range(retries):
        try:
            return psycopg.connect(DSN, autocommit=True)
        except Exception as exc:
            last = exc
            time.sleep(2)
    raise last


def scalar(cur, sql, params=None):
    cur.execute(sql, params or ())
    return cur.fetchone()[0]


def qrows(cur, sql, params=None):
    cur.execute(sql, params or ())
    return cur.fetchall()


def insert_order_batch(cur, count, start_day=181):
    before = scalar(cur, "SELECT COALESCE(MAX(order_id), 0) FROM orders")
    started = now_ms()
    cur.execute(
        """
        INSERT INTO orders (customer_id, status, created_at, total)
        SELECT
            (i %% 5000) + 1,
            'completed',
            TIMESTAMPTZ '2026-01-01' + ((%s + (i %% 20)) || ' days')::interval,
            25 + (i %% 150)
        FROM generate_series(1, %s) AS i
        """,
        (start_day, count),
    )
    cur.execute(
        """
        INSERT INTO order_items (order_id, line_no, product_id, quantity, unit_price)
        SELECT o.order_id, s.line_no, ((o.order_id + s.line_no) %% 500) + 1,
               1 + (o.order_id %% 3), 5 + ((o.order_id + s.line_no) %% 100)
        FROM orders o
        CROSS JOIN generate_series(1, 2) AS s(line_no)
        WHERE o.order_id > %s
        """,
        (before,),
    )
    return now_ms() - started


def measure_query(cur, sql):
    started = now_ms()
    cur.execute(sql)
    cur.fetchall()
    return now_ms() - started


def capture_error(cur, label, sql):
    try:
        cur.execute(sql)
        return {"label": label, "error": None}
    except Exception as exc:
        return {"label": label, "error": str(exc).strip()}


def refresh_with_readers(cur, label, concurrently):
    stop = threading.Event()
    samples = []

    def reader():
        rconn = psycopg.connect(DSN, autocommit=True)
        try:
            with rconn.cursor() as rcur:
                t0 = time.perf_counter()
                while not stop.is_set():
                    started = time.perf_counter()
                    try:
                        rcur.execute("SELECT COUNT(*) FROM daily_revenue_mat")
                        rcur.fetchone()
                        error = None
                    except Exception as exc:
                        error = str(exc).strip()
                    elapsed = (time.perf_counter() - started) * 1000
                    samples.append({
                        "t_ms": round((time.perf_counter() - t0) * 1000, 2),
                        "read_ms": round(elapsed, 2),
                        "error": error,
                    })
                    time.sleep(0.01)
        finally:
            rconn.close()

    insert_order_batch(cur, 1_500, start_day=220 + (1 if concurrently else 0))
    thread = threading.Thread(target=reader)
    thread.start()
    time.sleep(0.15)
    started = now_ms()
    sql = "REFRESH MATERIALIZED VIEW {}daily_revenue_mat".format("CONCURRENTLY " if concurrently else "")
    cur.execute(sql)
    duration = now_ms() - started
    time.sleep(0.5)
    stop.set()
    thread.join(timeout=5)
    baseline = sorted(s["read_ms"] for s in samples if s["read_ms"] < 20)
    median_baseline = baseline[len(baseline) // 2] if baseline else None
    max_read = max((s["read_ms"] for s in samples), default=None)
    return {
        "label": label,
        "concurrently": concurrently,
        "refresh_ms": round(duration, 2),
        "reader_samples": samples,
        "reader_median_baseline_ms": round(median_baseline, 2) if median_baseline else None,
        "reader_max_ms": round(max_read, 2) if max_read else None,
    }


def main():
    conn = connect()
    cur = conn.cursor()
    result = {
        "engine": "PostgreSQL",
        "image": "postgres:16-alpine",
        "dataset": {"orders": ORDER_COUNT, "order_items": ORDER_COUNT * 2},
        "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }

    cur.execute("SELECT version()")
    result["version"] = cur.fetchone()[0]

    started = now_ms()
    for stmt in [
        "DROP MATERIALIZED VIEW IF EXISTS daily_revenue_mat CASCADE",
        "DROP MATERIALIZED VIEW IF EXISTS mv_requirement_test CASCADE",
        "DROP MATERIALIZED VIEW IF EXISTS mv_unscannable_test CASCADE",
        "DROP VIEW IF EXISTS daily_revenue_report CASCADE",
        "DROP TABLE IF EXISTS materialized_view_refresh_log CASCADE",
        "DROP TABLE IF EXISTS order_items CASCADE",
        "DROP TABLE IF EXISTS orders CASCADE",
    ]:
        cur.execute(stmt)

    cur.execute(
        """
        CREATE TABLE orders (
            order_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            customer_id integer NOT NULL,
            status text NOT NULL,
            created_at timestamptz NOT NULL,
            total numeric(12,2) NOT NULL
        )
        """
    )
    cur.execute(
        """
        CREATE TABLE order_items (
            order_id bigint NOT NULL REFERENCES orders(order_id),
            line_no integer NOT NULL,
            product_id integer NOT NULL,
            quantity integer NOT NULL,
            unit_price numeric(12,2) NOT NULL,
            PRIMARY KEY (order_id, line_no)
        )
        """
    )
    cur.execute(
        """
        INSERT INTO orders (customer_id, status, created_at, total)
        SELECT
            (i %% 5000) + 1,
            CASE WHEN i %% 10 < 8 THEN 'completed' ELSE 'cancelled' END,
            TIMESTAMPTZ '2026-01-01' + ((i %% 180) || ' days')::interval + ((i %% 86400) || ' seconds')::interval,
            10 + (i %% 500)
        FROM generate_series(1, %s) AS i
        """,
        (ORDER_COUNT,),
    )
    cur.execute(
        """
        INSERT INTO order_items (order_id, line_no, product_id, quantity, unit_price)
        SELECT o.order_id, s.line_no, ((o.order_id + s.line_no) % 500) + 1,
               1 + (o.order_id % 3), 5 + ((o.order_id + s.line_no) % 100)
        FROM orders o
        CROSS JOIN generate_series(1, 2) AS s(line_no)
        """
    )
    cur.execute("CREATE INDEX idx_orders_created_status ON orders (created_at, status)")
    cur.execute("CREATE INDEX idx_order_items_order ON order_items (order_id)")
    cur.execute("ANALYZE orders")
    cur.execute("ANALYZE order_items")
    result["seed_ms"] = round(now_ms() - started, 2)

    report_sql = """
        SELECT date_trunc('day', o.created_at)::date AS day,
               COUNT(DISTINCT o.order_id) AS completed_orders,
               SUM(oi.quantity * oi.unit_price) AS revenue
        FROM orders o
        JOIN order_items oi ON oi.order_id = o.order_id
        WHERE o.status = 'completed'
        GROUP BY 1
    """
    cur.execute(f"CREATE VIEW daily_revenue_report AS {report_sql}")

    result["write_without_matview_ms"] = round(insert_order_batch(cur, 2_000, 240), 2)
    result["regular_view_ms"] = round(measure_query(cur, "SELECT * FROM daily_revenue_report"), 2)

    cur.execute("EXPLAIN (ANALYZE, COSTS OFF, TIMING OFF, SUMMARY ON) SELECT * FROM daily_revenue_report")
    result["regular_view_plan"] = "\n".join(row[0] for row in cur.fetchall())

    started = now_ms()
    cur.execute(f"CREATE MATERIALIZED VIEW daily_revenue_mat AS {report_sql} WITH DATA")
    result["create_matview_ms"] = round(now_ms() - started, 2)
    cur.execute("CREATE UNIQUE INDEX daily_revenue_mat_day_key ON daily_revenue_mat (day)")
    result["matview_read_ms"] = round(measure_query(cur, "SELECT * FROM daily_revenue_mat ORDER BY day"), 2)
    result["write_with_matview_ms"] = round(insert_order_batch(cur, 2_000, 260), 2)

    cur.execute("DROP MATERIALIZED VIEW IF EXISTS mv_requirement_test")
    cur.execute("CREATE MATERIALIZED VIEW mv_requirement_test AS SELECT 1 AS day, 10 AS revenue WITH DATA")
    errors = []
    errors.append(capture_error(cur, "concurrently_without_unique_index", "REFRESH MATERIALIZED VIEW CONCURRENTLY mv_requirement_test"))
    cur.execute("CREATE UNIQUE INDEX mv_requirement_partial_key ON mv_requirement_test (day) WHERE revenue > 0")
    errors.append(capture_error(cur, "concurrently_with_partial_unique_index", "REFRESH MATERIALIZED VIEW CONCURRENTLY mv_requirement_test"))
    cur.execute("DROP INDEX mv_requirement_partial_key")
    cur.execute("CREATE UNIQUE INDEX mv_requirement_expression_key ON mv_requirement_test ((day + 1))")
    errors.append(capture_error(cur, "concurrently_with_expression_unique_index", "REFRESH MATERIALIZED VIEW CONCURRENTLY mv_requirement_test"))
    cur.execute("DROP MATERIALIZED VIEW mv_requirement_test")
    cur.execute("CREATE MATERIALIZED VIEW mv_unscannable_test AS SELECT 1 AS day WITH NO DATA")
    errors.append(capture_error(cur, "select_unscannable_with_no_data", "SELECT * FROM mv_unscannable_test"))
    cur.execute("DROP MATERIALIZED VIEW mv_unscannable_test")
    result["requirement_errors"] = errors

    cur.execute(
        """
        INSERT INTO orders (customer_id, status, created_at, total)
        VALUES (42, 'completed', TIMESTAMPTZ '2026-07-01 10:00:00+00', 123.45)
        RETURNING order_id
        """
    )
    special_order = cur.fetchone()[0]
    cur.execute(
        "INSERT INTO order_items (order_id, line_no, product_id, quantity, unit_price) VALUES (%s, 1, 7, 3, 41.15)",
        (special_order,),
    )
    view_row = qrows(cur, "SELECT day, completed_orders, revenue FROM daily_revenue_report WHERE day = DATE '2026-07-01'")
    mat_before = qrows(cur, "SELECT day, completed_orders, revenue FROM daily_revenue_mat WHERE day = DATE '2026-07-01'")
    result["staleness"] = {
        "regular_view_row": [str(x) for x in view_row[0]] if view_row else None,
        "matview_before_refresh_row": [str(x) for x in mat_before[0]] if mat_before else None,
    }

    cur.execute(
        """
        CREATE TABLE materialized_view_refresh_log (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            view_name text NOT NULL,
            started_at timestamptz NOT NULL,
            finished_at timestamptz,
            status text NOT NULL,
            duration_ms integer,
            error text
        )
        """
    )

    refreshes = []
    for label, concurrently in [("blocking_refresh", False), ("concurrent_refresh", True)]:
        refresh_started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        item = refresh_with_readers(cur, label, concurrently)
        cur.execute(
            """
            INSERT INTO materialized_view_refresh_log
                (view_name, started_at, finished_at, status, duration_ms, error)
            VALUES ('daily_revenue_mat', %s, now(), 'success', %s, NULL)
            """,
            (refresh_started, int(item["refresh_ms"])),
        )
        refreshes.append(item)

    result["refreshes"] = refreshes
    mat_after = qrows(cur, "SELECT day, completed_orders, revenue FROM daily_revenue_mat WHERE day = DATE '2026-07-01'")
    result["staleness"]["matview_after_refresh_row"] = [str(x) for x in mat_after[0]] if mat_after else None

    result["sizes"] = {
        "orders_bytes": scalar(cur, "SELECT pg_total_relation_size('orders')"),
        "order_items_bytes": scalar(cur, "SELECT pg_total_relation_size('order_items')"),
        "daily_revenue_mat_bytes": scalar(cur, "SELECT pg_total_relation_size('daily_revenue_mat')"),
        "daily_revenue_mat_rows": scalar(cur, "SELECT COUNT(*) FROM daily_revenue_mat"),
    }
    cur.execute("SELECT view_name, status, duration_ms, error FROM materialized_view_refresh_log ORDER BY id")
    result["refresh_log_rows"] = [dict(zip(["view_name", "status", "duration_ms", "error"], row)) for row in cur.fetchall()]

    (OUT / "postgres-results.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    (OUT / "postgres-explain.txt").write_text(result["regular_view_plan"], encoding="utf-8")
    (OUT / "postgres-errors.txt").write_text("\n\n".join(f"{e['label']}:\n{e['error']}" for e in errors), encoding="utf-8")
    conn.close()
    print(json.dumps({k: result[k] for k in ["version", "seed_ms", "regular_view_ms", "create_matview_ms", "matview_read_ms"]}, indent=2))


if __name__ == "__main__":
    main()
