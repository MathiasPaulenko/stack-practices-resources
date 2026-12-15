"""Run one benchmark operation in an isolated process and print metrics as JSON."""

import argparse
import json
import sys
import time
from pathlib import Path

import pandas as pd
import xlsxwriter
from openpyxl import Workbook, load_workbook

from make_fixture import COLUMNS, generated_rows


def read_pandas(input_path: Path, engine: str) -> int:
    frame = pd.read_excel(input_path, sheet_name="Data", engine=engine)
    return len(frame)


def read_openpyxl(input_path: Path, read_only: bool) -> int:
    wb = load_workbook(input_path, read_only=read_only, data_only=True)
    ws = wb["Data"]
    count = sum(1 for _ in ws.iter_rows(values_only=True)) - 1
    wb.close()
    return count


def write_openpyxl(output_path: Path, rows: int, write_only: bool) -> int:
    wb = Workbook(write_only=write_only)
    ws = wb.create_sheet("Data") if write_only else wb.active
    if not write_only:
        ws.title = "Data"
    ws.append(COLUMNS)
    for row in generated_rows(rows):
        ws.append(row)
    wb.save(output_path)
    wb.close()
    return rows


def write_xlsxwriter(output_path: Path, rows: int, constant_memory: bool) -> int:
    options = {"constant_memory": True} if constant_memory else {}
    workbook = xlsxwriter.Workbook(output_path, options)
    worksheet = workbook.add_worksheet("Data")
    worksheet.write_row(0, 0, COLUMNS)
    for row_index, row in enumerate(generated_rows(rows), start=1):
        worksheet.write_row(row_index, 0, row)
    workbook.close()
    return rows


def write_pandas(output_path: Path, rows: int) -> int:
    frame = pd.DataFrame(generated_rows(rows), columns=COLUMNS)
    frame.to_excel(output_path, sheet_name="Data", index=False, engine="openpyxl")
    return len(frame)


def run(operation: str, rows: int, input_path: Path) -> dict:
    output_path = Path(f"bench-output-{operation}.xlsx")
    if output_path.exists():
        output_path.unlink()

    if operation == "pandas-openpyxl-read":
        row_count = read_pandas(input_path, "openpyxl")
    elif operation == "pandas-calamine-read":
        row_count = read_pandas(input_path, "calamine")
    elif operation == "openpyxl-normal-read":
        row_count = read_openpyxl(input_path, read_only=False)
    elif operation == "openpyxl-readonly-read":
        row_count = read_openpyxl(input_path, read_only=True)
    elif operation == "pandas-openpyxl-write":
        row_count = write_pandas(output_path, rows)
    elif operation == "openpyxl-normal-write":
        row_count = write_openpyxl(output_path, rows, write_only=False)
    elif operation == "openpyxl-writeonly-write":
        row_count = write_openpyxl(output_path, rows, write_only=True)
    elif operation == "xlsxwriter-write":
        row_count = write_xlsxwriter(output_path, rows, constant_memory=False)
    elif operation == "xlsxwriter-constant-memory-write":
        row_count = write_xlsxwriter(output_path, rows, constant_memory=True)
    else:
        raise ValueError(f"unknown operation: {operation}")

    return {
        "operation": operation,
        "rows": rows,
        "row_count": row_count,
        "output_bytes": output_path.stat().st_size if output_path.exists() else None,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("operation")
    parser.add_argument("rows", type=int)
    parser.add_argument("input_path")
    args = parser.parse_args()

    started = time.perf_counter()
    result = run(args.operation, args.rows, Path(args.input_path))
    result["operation_wall_seconds_inside"] = round(time.perf_counter() - started, 6)
    print(json.dumps(result, separators=(",", ":")))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        sys.exit(1)
