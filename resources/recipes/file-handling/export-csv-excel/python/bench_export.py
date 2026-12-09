"""Python export benchmark implementations.

Each mode reads the same rows from the SQLite fixture and writes an output
file. Memory is measured externally by scripts/run_benchmarks.py — these
implementations just do the work honestly.

Modes:
  csv-stream          cursor iteration + csv.writer, one row at a time
  csv-buffered        read all rows into a list first, then write
  pandas-memory       pd.read_sql_query (whole frame) + DataFrame.to_csv
  openpyxl-memory     regular Workbook, append rows, save .xlsx
  openpyxl-writeonly  write_only=True Workbook, save .xlsx
"""
import argparse
import csv
import sqlite3
import sys

COLUMNS = ["id", "name", "email", "company", "address", "balance", "created_at", "notes"]
QUERY = "SELECT id, name, email, company, address, balance, created_at, notes FROM users ORDER BY id LIMIT ?"


def rows_stream(db_path: str, limit: int):
    conn = sqlite3.connect(db_path)
    try:
        yield from conn.execute(QUERY, (limit,))
    finally:
        conn.close()


def rows_buffered(db_path: str, limit: int):
    conn = sqlite3.connect(db_path)
    try:
        return conn.execute(QUERY, (limit,)).fetchall()
    finally:
        conn.close()


def csv_stream(db_path: str, limit: int, out: str) -> None:
    with open(out, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(COLUMNS)
        for row in rows_stream(db_path, limit):
            writer.writerow(row)


def csv_buffered(db_path: str, limit: int, out: str) -> None:
    rows = rows_buffered(db_path, limit)
    with open(out, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(COLUMNS)
        writer.writerows(rows)


def pandas_memory(db_path: str, limit: int, out: str) -> None:
    import pandas as pd
    conn = sqlite3.connect(db_path)
    try:
        df = pd.read_sql_query(QUERY, conn, params=(limit,))
    finally:
        conn.close()
    df.to_csv(out, index=False)


def openpyxl_memory(db_path: str, limit: int, out: str) -> None:
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "users"
    ws.append(COLUMNS)
    for row in rows_stream(db_path, limit):
        ws.append(list(row))
    wb.save(out)


def openpyxl_writeonly(db_path: str, limit: int, out: str) -> None:
    from openpyxl import Workbook
    wb = Workbook(write_only=True)
    ws = wb.create_sheet("users")
    ws.append(COLUMNS)
    for row in rows_stream(db_path, limit):
        ws.append(list(row))
    wb.save(out)


MODES = {
    "csv-stream": csv_stream,
    "csv-buffered": csv_buffered,
    "pandas-memory": pandas_memory,
    "openpyxl-memory": openpyxl_memory,
    "openpyxl-writeonly": openpyxl_writeonly,
}

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=MODES)
    parser.add_argument("--db", required=True)
    parser.add_argument("--rows", type=int, required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    MODES[args.mode](args.db, args.rows, args.out)
    print(f"done {args.mode}", file=sys.stderr)
