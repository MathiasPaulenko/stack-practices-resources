"""One benchmark operation per process invocation, Python side.

Usage: python bench_op.py <op> <file>
Prints: rows=<n> checksum=<value>  — the harness verifies all ops agree.
"""

import sys

from pathlib import Path

RESULTS = Path(__file__).resolve().parent.parent / "results"


def checksum_row(row_values):
    # Positional checksum mirrored by the JS and Java runners:
    # numeric columns id/amount/ratio/seq (0,2,5,7) summed + len of name (col 1).
    total = 0.0
    for col in (0, 2, 5, 7):
        v = row_values[col] if col < len(row_values) else None
        if isinstance(v, (int, float)) and not isinstance(v, bool) and v == v:
            total += v
    name = row_values[1] if len(row_values) > 1 else None
    if isinstance(name, str):
        total += len(name)
    return total


def op_openpyxl_normal(path):
    from openpyxl import load_workbook
    wb = load_workbook(path)
    ws = wb.active
    rows = 0
    total = 0.0
    for row in ws.iter_rows(values_only=True):
        rows += 1
        total += checksum_row(row)
    wb.close()
    return rows, total


def op_openpyxl_readonly(path):
    from openpyxl import load_workbook
    wb = load_workbook(path, read_only=True)
    ws = wb.active
    rows = 0
    total = 0.0
    for row in ws.iter_rows(values_only=True):
        rows += 1
        total += checksum_row(row)
    wb.close()
    return rows, total


def op_pandas(path, engine):
    import warnings
    warnings.simplefilter("ignore")
    import pandas as pd
    df = pd.read_excel(path, engine=engine)
    rows = len(df)
    total = 0.0
    for row in df.itertuples(index=False, name=None):
        total += checksum_row(row)
    return rows, total


def main():
    op = sys.argv[1]
    path = sys.argv[2] if len(sys.argv) > 2 else str(RESULTS / "big.xlsx")
    if op == "openpyxl-normal":
        rows, total = op_openpyxl_normal(path)
    elif op == "openpyxl-readonly":
        rows, total = op_openpyxl_readonly(path)
    elif op == "pandas-openpyxl":
        rows, total = op_pandas(path, "openpyxl")
    elif op == "pandas-calamine":
        rows, total = op_pandas(path, "calamine")
    else:
        raise SystemExit(f"unknown op {op}")
    print(f"rows={rows} checksum={total:.2f}")


if __name__ == "__main__":
    main()
