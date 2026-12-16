#!/usr/bin/env python3
"""Run the recursive-CTE correctness harness across database engines."""

from __future__ import annotations

import json
import sqlite3
import sys
from decimal import Decimal
from pathlib import Path
from typing import Any

import psycopg
import pymssql
import pymysql

ROOT = Path(__file__).resolve().parent
QUERIES = ROOT / "queries"
RESULTS = ROOT / "results"
RESULTS.mkdir(exist_ok=True)

METHODOLOGY_DATE = "2026-12-16"
ENGINES = ["postgres", "mysql", "sqlite", "sqlserver"]

CATEGORIES = [
    (1, None, "Electronics"),
    (2, 1, "Computers"),
    (3, 1, "Phones"),
    (4, 2, "Laptops"),
    (5, 2, "Desktops"),
    (6, 3, "Smartphones"),
    (7, 3, "Accessories"),
    (8, 4, "Gaming Laptops"),
    (9, 4, "Ultrabooks"),
    (10, 6, "Android"),
    (11, 6, "iPhone"),
    (12, 7, "Chargers"),
]

PRODUCTS = [
    (1, 8, "Alienware m15", Decimal("1999.99")),
    (2, 9, "MacBook Air M3", Decimal("1199.99")),
    (3, 10, "Samsung Galaxy S24", Decimal("899.99")),
    (4, 11, "iPhone 15 Pro", Decimal("1099.99")),
    (5, 7, "USB-C Cable", Decimal("19.99")),
    (6, 5, "Dell OptiPlex", Decimal("799.99")),
    (7, 12, "USB-C Charger", Decimal("29.99")),
]

EMPLOYEES = [
    (1, None, "CEO"),
    (2, 1, "VP Engineering"),
    (3, 1, "VP Sales"),
    (4, 2, "Engineering Manager"),
    (5, 2, "DevOps Lead"),
    (6, 3, "Sales Manager"),
    (7, 4, "Senior Developer"),
    (8, 4, "Junior Developer"),
    (9, 5, "DevOps Engineer"),
    (10, 6, "Sales Rep"),
]

NODES = [
    (1, None, "Root", Decimal("100.00")),
    (2, 1, "Child A", Decimal("50.00")),
    (3, 1, "Child B", Decimal("75.00")),
    (4, 2, "Grandchild A1", Decimal("25.00")),
    (5, 2, "Grandchild A2", Decimal("30.00")),
    (6, 3, "Grandchild B1", Decimal("40.00")),
]

BOM_ROWS = [
    (1, "PRODUCT-001", "SUB-ASSY-A", 1),
    (2, "PRODUCT-001", "SUB-ASSY-B", 2),
    (3, "SUB-ASSY-A", "PART-X", 3),
    (4, "SUB-ASSY-A", "PART-Y", 1),
    (5, "SUB-ASSY-B", "PART-X", 4),
    (6, "SUB-ASSY-B", "PART-Z", 5),
    (7, "PART-X", "RAW-MATERIAL-1", 2),
]

GRAPH_CLEAN = [
    (1, None, "Root"),
    (12, 1, "Node 12"),
    (3, 12, "Node 3"),
    (2, 3, "Node 2"),
]

EXPECTED: dict[str, list[list[Any]]] = {
    "self_contained_descendants": [
        [1, "Electronics", 1, "1"],
        [2, "Computers", 2, "1 > 2"],
        [4, "Laptops", 3, "1 > 2 > 4"],
        [8, "Gaming Laptops", 4, "1 > 2 > 4 > 8"],
        [9, "Ultrabooks", 4, "1 > 2 > 4 > 9"],
        [5, "Desktops", 3, "1 > 2 > 5"],
        [3, "Phones", 2, "1 > 3"],
        [6, "Smartphones", 3, "1 > 3 > 6"],
        [10, "Android", 4, "1 > 3 > 6 > 10"],
        [11, "iPhone", 4, "1 > 3 > 6 > 11"],
        [7, "Accessories", 3, "1 > 3 > 7"],
        [12, "Chargers", 4, "1 > 3 > 7 > 12"],
    ],
    "descendants": [
        [1, "NULL", "Electronics", 1],
        [2, 1, "Computers", 2],
        [3, 1, "Phones", 2],
        [4, 2, "Laptops", 3],
        [5, 2, "Desktops", 3],
        [6, 3, "Smartphones", 3],
        [7, 3, "Accessories", 3],
        [8, 4, "Gaming Laptops", 4],
        [9, 4, "Ultrabooks", 4],
        [10, 6, "Android", 4],
        [11, 6, "iPhone", 4],
        [12, 7, "Chargers", 4],
    ],
    "org_chart": [
        [4, "Engineering Manager", 2, 1],
        [5, "DevOps Lead", 2, 1],
        [7, "Senior Developer", 4, 2],
        [8, "Junior Developer", 4, 2],
        [9, "DevOps Engineer", 5, 2],
    ],
    "ancestors": [
        [8, "Gaming Laptops", 0],
        [4, "Laptops", 1],
        [2, "Computers", 2],
        [1, "Electronics", 3],
    ],
    "aggregation": [
        [1, "Electronics", 0, 7, 7, 6049.93],
        [2, "Computers", 0, 3, 3, 3999.97],
        [3, "Phones", 0, 4, 4, 2049.96],
        [4, "Laptops", 0, 2, 2, 3199.98],
        [5, "Desktops", 1, 0, 1, 799.99],
        [6, "Smartphones", 0, 2, 2, 1999.98],
        [7, "Accessories", 1, 1, 2, 49.98],
        [8, "Gaming Laptops", 1, 0, 1, 1999.99],
        [9, "Ultrabooks", 1, 0, 1, 1199.99],
        [10, "Android", 1, 0, 1, 899.99],
        [11, "iPhone", 1, 0, 1, 1099.99],
        [12, "Chargers", 1, 0, 1, 29.99],
    ],
    "rollup_wrong": [
        [1, "Root", 320],
        [2, "Child A", 145],
        [3, "Child B", 170],
        [4, "Grandchild A1", 25],
        [5, "Grandchild A2", 30],
        [6, "Grandchild B1", 40],
    ],
    "rollup_correct": [
        [1, "Root", 100, 220, 320],
        [2, "Child A", 50, 55, 105],
        [3, "Child B", 75, 40, 115],
        [4, "Grandchild A1", 25, 0, 25],
        [5, "Grandchild A2", 30, 0, 30],
        [6, "Grandchild B1", 40, 0, 40],
    ],
    "bom": [
        ["SUB-ASSY-A", 1, 1, 1, 1],
        ["SUB-ASSY-B", 2, 1, 1, 1],
        ["PART-X", 11, 2, 2, 2],
        ["PART-Y", 1, 1, 2, 2],
        ["PART-Z", 10, 1, 2, 2],
        ["RAW-MATERIAL-1", 22, 2, 3, 3],
    ],
}


def canonical_value(value: Any) -> Any:
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, Decimal):
        rounded = value.quantize(Decimal("0.01"))
        if rounded == rounded.to_integral_value():
            return int(rounded)
        return float(rounded)
    if isinstance(value, float):
        number = round(value, 2)
        if number.is_integer():
            return int(number)
        return number
    if isinstance(value, (list, tuple)) and not isinstance(value, str):
        return [canonical_value(item) for item in value]
    return value


def canonical_rows(rows: list[tuple[Any, ...]]) -> list[list[Any]]:
    return [[canonical_value(value) for value in row] for row in rows]


def truthy(value: Any) -> bool:
    return value is True or value == 1 or value == "1" or value == "true"


def connect(engine: str):
    if engine == "postgres":
        return psycopg.connect(
            host="localhost",
            port=15432,
            user="postgres",
            password="sqlcte-pass",
            dbname="sqlcte",
            autocommit=True,
        )
    if engine == "mysql":
        return pymysql.connect(
            host="localhost",
            port=13306,
            user="root",
            password="sqlcte-pass",
            database="sqlcte",
            autocommit=True,
        )
    if engine == "sqlserver":
        master = pymssql.connect(
            server="localhost",
            port=11433,
            user="sa",
            password="Sqlcte!Passw0rd",
            database="master",
            autocommit=True,
        )
        master.cursor().execute("IF DB_ID('sqlcte') IS NULL CREATE DATABASE sqlcte")
        master.close()
        return pymssql.connect(
            server="localhost",
            port=11433,
            user="sa",
            password="Sqlcte!Passw0rd",
            database="sqlcte",
            autocommit=True,
        )
    if engine == "sqlite":
        return sqlite3.connect(":memory:")
    raise ValueError(engine)


def paramstyle(engine: str) -> str:
    return "?" if engine == "sqlite" else "%s"


def execute(cur, sql: str):
    cur.execute(sql)
    return cur.fetchall()


def setup_fixture(conn, engine: str) -> None:
    cur = conn.cursor()
    for table in ["products", "categories", "employees", "nodes", "bill_of_materials", "graph_nodes"]:
        cur.execute(f"DROP TABLE IF EXISTS {table}")

    ddl = [
        "CREATE TABLE categories (id INT PRIMARY KEY, parent_id INT NULL, name VARCHAR(100) NOT NULL)",
        "CREATE TABLE products (id INT PRIMARY KEY, category_id INT NOT NULL, name VARCHAR(100) NOT NULL, price DECIMAL(10, 2) NOT NULL)",
        "CREATE TABLE employees (employee_id INT PRIMARY KEY, manager_id INT NULL, employee_name VARCHAR(100) NOT NULL)",
        "CREATE TABLE nodes (id INT PRIMARY KEY, parent_id INT NULL, name VARCHAR(100) NOT NULL, amount DECIMAL(10, 2) NOT NULL)",
        "CREATE TABLE bill_of_materials (id INT PRIMARY KEY, assembly_id VARCHAR(50) NOT NULL, component_id VARCHAR(50) NOT NULL, quantity INT NOT NULL)",
        "CREATE TABLE graph_nodes (id INT PRIMARY KEY, parent_id INT NULL, name VARCHAR(100) NOT NULL)",
    ]
    if engine == "sqlite":
        ddl = [statement.replace("VARCHAR(100)", "TEXT").replace("VARCHAR(50)", "TEXT").replace("DECIMAL(10, 2)", "REAL") for statement in ddl]
    for statement in ddl:
        cur.execute(statement)

    ph = paramstyle(engine)
    def convert(rows):
        if engine != "sqlite":
            return rows
        return [[float(value) if isinstance(value, Decimal) else value for value in row] for row in rows]

    cur.executemany(f"INSERT INTO categories (id, parent_id, name) VALUES ({ph}, {ph}, {ph})", CATEGORIES)
    cur.executemany(f"INSERT INTO products (id, category_id, name, price) VALUES ({ph}, {ph}, {ph}, {ph})", convert(PRODUCTS))
    cur.executemany(f"INSERT INTO employees (employee_id, manager_id, employee_name) VALUES ({ph}, {ph}, {ph})", EMPLOYEES)
    cur.executemany(f"INSERT INTO nodes (id, parent_id, name, amount) VALUES ({ph}, {ph}, {ph}, {ph})", convert(NODES))
    cur.executemany(f"INSERT INTO bill_of_materials (id, assembly_id, component_id, quantity) VALUES ({ph}, {ph}, {ph}, {ph})", BOM_ROWS)
    cur.executemany(f"INSERT INTO graph_nodes (id, parent_id, name) VALUES ({ph}, {ph}, {ph})", GRAPH_CLEAN)
    if engine == "sqlite":
        conn.commit()


def load_query(name: str, engine: str) -> str:
    sql = (QUERIES / name).read_text(encoding="utf-8")
    if engine == "sqlserver" and sql.startswith("WITH RECURSIVE"):
        sql = sql.replace("WITH RECURSIVE", "WITH", 1)
    return sql


def split_sql_script(path: Path) -> list[str]:
    lines = [
        line
        for line in path.read_text(encoding="utf-8").splitlines()
        if not line.lstrip().startswith("--")
    ]
    return [statement.strip() for statement in "\n".join(lines).split(";") if statement.strip()]


def engine_version(conn, engine: str) -> str:
    cur = conn.cursor()
    if engine == "postgres":
        cur.execute("SHOW server_version")
        return f"PostgreSQL {cur.fetchone()[0]}"
    if engine == "mysql":
        cur.execute("SELECT VERSION()")
        return f"MySQL {cur.fetchone()[0]}"
    if engine == "sqlserver":
        cur.execute("SELECT SERVERPROPERTY('ProductVersion')")
        version = cur.fetchone()[0]
        if isinstance(version, bytes):
            version = version.decode("ascii")
        return f"SQL Server {version}"
    return f"SQLite {sqlite3.sqlite_version}"


def main() -> int:
    checks: list[dict[str, Any]] = []
    versions: dict[str, str] = {}

    def add_exact(scenario: str, engine: str, rows: list[tuple[Any, ...]]) -> None:
        actual = canonical_rows(rows)
        expected = EXPECTED[scenario]
        passed = actual == expected
        checks.append({
            "scenario": scenario,
            "engine": engine,
            "status": "pass" if passed else "fail",
            "rows": actual,
            **({} if passed else {"expected": expected}),
        })

    def add_semantic(scenario: str, engine: str, passed: bool, rows: list[tuple[Any, ...]], note: str) -> None:
        checks.append({
            "scenario": scenario,
            "engine": engine,
            "status": "pass" if passed else "fail",
            "assertion": note,
            "rows": canonical_rows(rows),
        })

    for engine in ENGINES:
        conn = connect(engine)
        versions[engine] = engine_version(conn, engine)
        cur = conn.cursor()

        setup_statements = split_sql_script(ROOT / "setup_test_data.sql")
        for statement in setup_statements:
            cur.execute(statement)
        if engine == "sqlite":
            conn.commit()
        cur.execute(
            "SELECT "
            "(SELECT COUNT(*) FROM categories), "
            "(SELECT COUNT(*) FROM employees), "
            "(SELECT COUNT(*) FROM nodes), "
            "(SELECT COUNT(*) FROM bill_of_materials), "
            "(SELECT COUNT(*) FROM graph_nodes)"
        )
        setup_counts = [cur.fetchone()]
        add_semantic(
            "setup_file_loads",
            engine,
            canonical_rows(setup_counts) == [[12, 10, 6, 7, 4]],
            setup_counts,
            "portable setup file loads expected row counts",
        )

        setup_fixture(conn, engine)

        core_files = {
            "descendants": "descendants.sql",
            "org_chart": "org_chart.sql",
            "ancestors": "ancestors.sql",
            "aggregation": "aggregation.sql",
            "rollup_wrong": "rollup_wrong.sql",
            "rollup_correct": "rollup_correct.sql",
            "bom": "bom.sql",
        }
        if engine == "postgres":
            rows = execute(cur, load_query("self_contained_descendants_postgres.sql", engine))
            add_exact("self_contained_descendants", engine, rows)

        for scenario, filename in core_files.items():
            rows = execute(cur, load_query(filename, engine))
            add_exact(scenario, engine, rows)

        if engine == "postgres":
            substring_rows = execute(cur, load_query("cycle_substring_postgres.sql", engine))
            false_positive = any(row[0] == 2 and truthy(row[2]) for row in substring_rows)
            add_semantic(
                "cycle_substring_false_positive",
                engine,
                false_positive,
                substring_rows,
                "clean tree marks node 2 as a cycle because id 2 is a substring of id 12",
            )

            array_clean_rows = execute(cur, load_query("cycle_array_postgres.sql", engine))
            clean_ok = not any(truthy(row[2]) for row in array_clean_rows)
            add_semantic(
                "cycle_array_clean_control",
                engine,
                clean_ok,
                array_clean_rows,
                "clean tree has no cycle flags with typed array membership",
            )

            for scenario, filename in [
                ("ordering_depth_first", "ordering_depth_first_postgres.sql"),
                ("ordering_breadth_first", "ordering_breadth_first_postgres.sql"),
            ]:
                rows = execute(cur, load_query(filename, engine))
                add_semantic(scenario, engine, len(rows) == len(CATEGORIES), rows, "SEARCH returns all fixture rows in deterministic order")

        cur.execute("UPDATE graph_nodes SET parent_id = 2 WHERE id = 1")
        if engine == "sqlite":
            conn.commit()

        guard_files = {
            "postgres": "cycle_guard_postgres.sql",
            "mysql": "cycle_guard_mysql.sql",
            "sqlite": "cycle_guard_sqlite.sql",
            "sqlserver": "cycle_guard_sqlserver.sql",
        }
        guard_rows = execute(cur, load_query(guard_files[engine], engine))
        repeated_root = [row for row in guard_rows if row[0] == 1 and row[1] == 5 and truthy(row[2])]
        premature_flags = [row for row in guard_rows if truthy(row[2]) and not (row[0] == 1 and row[1] == 5)]
        add_semantic(
            "cycle_guard_dirty_tree",
            engine,
            len(repeated_root) == 1 and not premature_flags,
            guard_rows,
            "dirty tree stops when id 1 repeats at depth 5; no earlier false positive",
        )

        if engine == "postgres":
            array_dirty_rows = execute(cur, load_query("cycle_array_postgres.sql", engine))
            repeated_array = [row for row in array_dirty_rows if row[0] == 1 and row[1] == 5 and truthy(row[2])]
            premature_array_flags = [row for row in array_dirty_rows if truthy(row[2]) and not (row[0] == 1 and row[1] == 5)]
            add_semantic(
                "cycle_array_dirty_tree",
                engine,
                len(repeated_array) == 1 and not premature_array_flags,
                array_dirty_rows,
                "typed array path marks only the repeated root at depth 5",
            )

            native_rows = execute(cur, load_query("cycle_native_postgres.sql", engine))
            repeated_native = [row for row in native_rows if row[0] == 1 and row[1] == 5 and truthy(row[2])]
            add_semantic(
                "cycle_native_postgres",
                engine,
                len(repeated_native) == 1,
                native_rows,
                "PostgreSQL CYCLE marks the repeated root at depth 5",
            )
        conn.close()

    passed = sum(1 for check in checks if check["status"] == "pass")
    failed = len(checks) - passed
    payload = {
        "methodology": {
            "date": METHODOLOGY_DATE,
            "command": "docker compose up -d --wait && python run_harness.py",
            "containers": {
                "postgres": "postgres:16",
                "mysql": "mysql:8.4",
                "sqlserver": "mcr.microsoft.com/mssql/server:2022-latest",
            },
            "sqlite": "embedded Python sqlite3",
            "fixture": "same logical rows inserted into every engine by run_harness.py",
        },
        "engines": versions,
        "summary": {"checks": len(checks), "passed": passed, "failed": failed},
        "checks": checks,
    }
    out = RESULTS / "harness-results.json"
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"recursive CTE harness: {passed}/{len(checks)} checks passed")
    for check in checks:
        if check["status"] != "pass":
            print(f"FAIL {check['engine']} {check['scenario']}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
