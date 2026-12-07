import json
import time
from pathlib import Path

import pymssql

OUT = Path(__file__).resolve().parents[1] / "results"
OUT.mkdir(exist_ok=True)
ORDER_COUNT = 500_000
PASSWORD = "Lab!23456789"


def now_ms():
    return time.perf_counter() * 1000


def connect_master(retries=90):
    last = None
    for _ in range(retries):
        try:
            conn = pymssql.connect("localhost", "sa", PASSWORD, "master", port=51433, login_timeout=5, timeout=30)
            conn.autocommit(True)
            return conn
        except Exception as exc:
            last = exc
            time.sleep(2)
    raise last


def execute(cur, sql):
    cur.execute(sql)


def measure(cur, sql):
    started = now_ms()
    cur.execute(sql)
    try:
        cur.fetchall()
    except Exception:
        pass
    return now_ms() - started


def number_rows(count):
    return f"""
    WITH d(x) AS (
        SELECT 0 UNION ALL SELECT 1 UNION ALL SELECT 2 UNION ALL SELECT 3 UNION ALL SELECT 4
        UNION ALL SELECT 5 UNION ALL SELECT 6 UNION ALL SELECT 7 UNION ALL SELECT 8 UNION ALL SELECT 9
    ), nums AS (
        SELECT TOP ({count}) ROW_NUMBER() OVER (ORDER BY (SELECT NULL)) AS n
        FROM d a CROSS JOIN d b CROSS JOIN d c CROSS JOIN d d CROSS JOIN d e CROSS JOIN d f
    )
    """


def insert_batch(cur, base_id, count=5000):
    sql = number_rows(count) + f"""
    INSERT INTO dbo.orders (order_id, customer_id, status, created_at, total)
    SELECT {base_id} + n,
           (n % 5000) + 1,
           'completed',
           DATEADD(day, 220 + (n % 20), CAST('2026-01-01' AS datetime2)),
           25 + (n % 150)
    FROM nums;

    """ + number_rows(count) + f"""
    INSERT INTO dbo.order_items (order_id, line_no, product_id, quantity, unit_price)
    SELECT {base_id} + nums.n, s.line_no,
           (({base_id} + nums.n + s.line_no) % 500) + 1,
           1 + (({base_id} + nums.n) % 3),
           5 + (({base_id} + nums.n + s.line_no) % 100)
    FROM nums
    CROSS JOIN (VALUES (1), (2)) AS s(line_no);
    """
    return measure(cur, sql)


def create_tables(cur):
    for obj, typ in [
        ("BadNoCountBig", "V"),
        ("DailyRevenueIndexed", "V"),
        ("DailyRevenueReport", "V"),
        ("order_items", "U"),
        ("orders", "U"),
    ]:
        execute(cur, f"IF OBJECT_ID('dbo.{obj}', '{typ}') IS NOT NULL DROP {'VIEW' if typ == 'V' else 'TABLE'} dbo.{obj}")

    execute(cur, """
    CREATE TABLE dbo.orders (
        order_id bigint NOT NULL PRIMARY KEY,
        customer_id int NOT NULL,
        status varchar(20) NOT NULL,
        created_at datetime2 NOT NULL,
        total decimal(12,2) NOT NULL
    )
    """)
    execute(cur, """
    CREATE TABLE dbo.order_items (
        order_id bigint NOT NULL,
        line_no int NOT NULL,
        product_id int NOT NULL,
        quantity int NOT NULL,
        unit_price decimal(12,2) NOT NULL,
        CONSTRAINT pk_order_items PRIMARY KEY (order_id, line_no)
    )
    """)
    execute(cur, "CREATE INDEX ix_orders_created_status ON dbo.orders (created_at, status)")
    execute(cur, "CREATE INDEX ix_order_items_order ON dbo.order_items (order_id)")


def seed(cur):
    started = now_ms()
    execute(cur, number_rows(ORDER_COUNT) + """
    INSERT INTO dbo.orders (order_id, customer_id, status, created_at, total)
    SELECT n,
           (n % 5000) + 1,
           CASE WHEN n % 10 < 8 THEN 'completed' ELSE 'cancelled' END,
           DATEADD(second, n % 86400, DATEADD(day, n % 180, CAST('2026-01-01' AS datetime2))),
           10 + (n % 500)
    FROM nums
    """)
    execute(cur, """
    INSERT INTO dbo.order_items (order_id, line_no, product_id, quantity, unit_price)
    SELECT o.order_id, s.line_no, ((o.order_id + s.line_no) % 500) + 1,
           1 + (o.order_id % 3), 5 + ((o.order_id + s.line_no) % 100)
    FROM dbo.orders o
    CROSS JOIN (VALUES (1), (2)) AS s(line_no)
    """)
    execute(cur, "UPDATE STATISTICS dbo.orders")
    execute(cur, "UPDATE STATISTICS dbo.order_items")
    return now_ms() - started


def main():
    master = connect_master()
    mcur = master.cursor()
    mcur.execute("IF DB_ID('labdb') IS NULL CREATE DATABASE labdb")
    master.close()

    conn = pymssql.connect("localhost", "sa", PASSWORD, "labdb", port=51433, login_timeout=5, timeout=120)
    conn.autocommit(True)
    cur = conn.cursor()
    result = {
        "engine": "SQL Server",
        "image": "mcr.microsoft.com/mssql/server:2022-latest",
        "dataset": {"orders": ORDER_COUNT, "order_items": ORDER_COUNT * 2},
        "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "measured_on": "Developer edition container; automatic indexed-view matching is edition-dependent",
    }
    cur.execute("SELECT CAST(SERVERPROPERTY('ProductVersion') AS nvarchar(128)), CAST(SERVERPROPERTY('Edition') AS nvarchar(128))")
    result["version"], result["edition"] = cur.fetchone()

    create_tables(cur)
    result["seed_ms"] = round(seed(cur), 2)

    execute(cur, """
    CREATE VIEW dbo.DailyRevenueReport
    AS
    SELECT CAST(o.created_at AS date) AS day,
           COUNT(DISTINCT o.order_id) AS completed_orders,
           SUM(oi.quantity * oi.unit_price) AS revenue
    FROM dbo.orders o
    JOIN dbo.order_items oi ON oi.order_id = o.order_id
    WHERE o.status = 'completed'
    GROUP BY CAST(o.created_at AS date)
    """)
    result["regular_view_ms"] = round(measure(cur, "SELECT * FROM dbo.DailyRevenueReport"), 2)

    result["write_without_indexed_view_ms"] = round(insert_batch(cur, 900000), 2)

    errors = []
    try:
        execute(cur, """
        CREATE VIEW dbo.BadNoCountBig
        WITH SCHEMABINDING
        AS
        SELECT CAST(o.created_at AS date) AS day, SUM(oi.quantity * oi.unit_price) AS revenue
        FROM dbo.orders o
        JOIN dbo.order_items oi ON oi.order_id = o.order_id
        WHERE o.status = 'completed'
        GROUP BY CAST(o.created_at AS date)
        """)
        execute(cur, "CREATE UNIQUE CLUSTERED INDEX IX_BadNoCountBig ON dbo.BadNoCountBig(day)")
        errors.append({"label": "grouped_indexed_view_without_count_big", "error": None})
    except Exception as exc:
        errors.append({"label": "grouped_indexed_view_without_count_big", "error": str(exc).strip()})
    try:
        execute(cur, "IF OBJECT_ID('dbo.BadNoCountBig', 'V') IS NOT NULL DROP VIEW dbo.BadNoCountBig")
    except Exception:
        pass

    started = now_ms()
    for stmt in [
        "SET ANSI_NULLS ON",
        "SET ANSI_PADDING ON",
        "SET ANSI_WARNINGS ON",
        "SET ARITHABORT ON",
        "SET CONCAT_NULL_YIELDS_NULL ON",
        "SET QUOTED_IDENTIFIER ON",
        "SET NUMERIC_ROUNDABORT OFF",
    ]:
        execute(cur, stmt)
    execute(cur, """
    CREATE VIEW dbo.DailyRevenueIndexed
    WITH SCHEMABINDING
    AS
    SELECT CAST(o.created_at AS date) AS day,
           COUNT_BIG(*) AS item_rows,
           SUM(oi.quantity * oi.unit_price) AS revenue
    FROM dbo.orders o
    JOIN dbo.order_items oi ON oi.order_id = o.order_id
    WHERE o.status = 'completed'
    GROUP BY CAST(o.created_at AS date)
    """)
    execute(cur, "CREATE UNIQUE CLUSTERED INDEX IX_DailyRevenueIndexed_Day ON dbo.DailyRevenueIndexed(day)")
    result["create_indexed_view_ms"] = round(now_ms() - started, 2)
    result["indexed_view_noexpand_ms"] = round(measure(cur, "SELECT * FROM dbo.DailyRevenueIndexed WITH (NOEXPAND) ORDER BY day"), 2)

    result["write_with_indexed_view_ms"] = round(insert_batch(cur, 910000), 2)
    result["write_ratio"] = round(result["write_with_indexed_view_ms"] / result["write_without_indexed_view_ms"], 2)

    cur.execute("SELECT COUNT(*) FROM dbo.DailyRevenueIndexed WITH (NOEXPAND)")
    result["indexed_view_rows"] = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM dbo.orders")
    result["orders_rows"] = cur.fetchone()[0]
    result["errors"] = errors
    result["artifact_note"] = "The write comparison inserts 5,000 orders plus 10,000 items before and after creating the indexed view on the same base tables. SQL Server maintains indexed views synchronously; there is no refresh command."

    (OUT / "sqlserver-results.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    (OUT / "sqlserver-errors.txt").write_text("\n\n".join(f"{e['label']}:\n{e['error']}" for e in errors), encoding="utf-8")
    conn.close()
    print(json.dumps({k: result[k] for k in ["version", "edition", "seed_ms", "regular_view_ms", "create_indexed_view_ms", "indexed_view_noexpand_ms", "write_ratio"]}, indent=2))


if __name__ == "__main__":
    main()
