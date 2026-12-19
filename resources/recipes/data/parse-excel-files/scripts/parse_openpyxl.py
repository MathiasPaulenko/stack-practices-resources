"""Probe extraction with openpyxl — canonical cell-by-cell output.

Prints pipe-separated lines: probe|coord|type|value
Run twice by run_extract_all: default mode and data_only=True.
"""

import datetime
import sys
from pathlib import Path

from openpyxl import load_workbook

# cp1252 stdout on Windows pre-3.15 — reconfigure or the unicode probe rows crash print()
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

RESULTS = Path(__file__).resolve().parent.parent / "results"

PROBES = [
    ("plain_text", "B2"),
    ("unicode", "B3"),
    ("integer", "B4"),
    ("float", "B5"),
    ("date", "B6"),
    ("datetime", "B7"),
    ("leading_zero", "B8"),
    ("bool_true", "B9"),
    ("bool_false", "B10"),
    ("formula_cached", "B11"),
    ("formula_nocache", "B12"),
    ("empty_cell", "B13"),
    ("merged_value", "B14"),
    ("merged_absorbed", "C14"),
    ("empty_string", "B15"),
]

EPOCH_PROBES = [
    ("date1904_epoch", "B2"),
    ("integer", "B3"),
]


def fmt(value):
    if value is None:
        return "None"
    if isinstance(value, datetime.datetime):
        return value.isoformat(sep=" ")
    return repr(value)


def probe(path, sheet, probes):
    for name, coord in probes:
        cell = sheet[coord]
        yield f"{name}|{coord}|{type(cell.value).__name__}|{fmt(cell.value)}"


def main():
    data_only = "--data-only" in sys.argv
    mode = "data_only" if data_only else "default"
    wb = load_workbook(RESULTS / "fixture.xlsx", data_only=data_only)
    ws = wb["Probe"]
    print(f"# openpyxl mode={mode}")
    for line in probe("fixture.xlsx", ws, PROBES):
        print(line)
    wb.close()

    wb = load_workbook(RESULTS / "fixture-1904.xlsx", data_only=data_only)
    ws = wb["Probe"]
    print("# fixture-1904.xlsx")
    for line in probe("fixture-1904.xlsx", ws, EPOCH_PROBES):
        print(line)
    wb.close()


if __name__ == "__main__":
    main()
