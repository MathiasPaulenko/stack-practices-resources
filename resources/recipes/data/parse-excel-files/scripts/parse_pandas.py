"""Probe extraction with pandas — what read_excel actually hands you.

pandas is column-oriented, so the probe reads the Probe sheet positionally
and reports the Python type of each probed cell. Run with --engine openpyxl
or calamine.
"""

import sys
import warnings
from pathlib import Path

import pandas as pd

# cp1252 stdout on Windows pre-3.15 — reconfigure or the unicode probe rows crash print()
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

RESULTS = Path(__file__).resolve().parent.parent / "results"

# (probe name, sheet row 1-based, column index 0-based: B=1, C=2)
PROBES = [
    ("plain_text", 2, 1),
    ("unicode", 3, 1),
    ("integer", 4, 1),
    ("float", 5, 1),
    ("date", 6, 1),
    ("datetime", 7, 1),
    ("leading_zero", 8, 1),
    ("bool_true", 9, 1),
    ("bool_false", 10, 1),
    ("formula_cached", 11, 1),
    ("formula_nocache", 12, 1),
    ("empty_cell", 13, 1),
    ("merged_value", 14, 1),
    ("merged_absorbed", 14, 2),
    ("empty_string", 15, 1),
]

EPOCH_PROBES = [
    ("date1904_epoch", 2, 1),
    ("integer", 3, 1),
]


def is_nan(value):
    return isinstance(value, float) and value != value


def fmt(value):
    if is_nan(value):
        return "NaN"
    if value is None:
        return "None"
    if hasattr(value, "isoformat") and not isinstance(value, str):
        return value.isoformat()
    return repr(value)


def typename(value):
    if is_nan(value):
        return "NaN-float"
    return type(value).__name__


def probe_file(path, engine, probes):
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        df = pd.read_excel(path, sheet_name="Probe", header=None, engine=engine)
    for w in caught:
        print(f"# WARNING {w.category.__name__}: {str(w.message).splitlines()[0]}")
    for name, row, col in probes:
        try:
            v = df.iloc[row - 1, col]
        except (IndexError, KeyError):
            print(f"{name}|r{row}c{col}|missing|<absent from frame>")
            continue
        print(f"{name}|r{row}c{col}|{typename(v)}|{fmt(v)}")


def main():
    engine = "openpyxl"
    if "--engine" in sys.argv:
        engine = sys.argv[sys.argv.index("--engine") + 1]
    print(f"# pandas engine={engine} pandas={pd.__version__}")
    probe_file(RESULTS / "fixture.xlsx", engine, PROBES)
    print("# fixture-1904.xlsx")
    probe_file(RESULTS / "fixture-1904.xlsx", engine, EPOCH_PROBES)


if __name__ == "__main__":
    main()
