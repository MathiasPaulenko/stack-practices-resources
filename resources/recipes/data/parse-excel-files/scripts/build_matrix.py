"""Merge the canonical extraction outputs into results/extraction-matrix.json.

The matrix is the dataset behind the recipe's central table: for each probe
cell class, what type/value each library actually returned when parsing the
same fixture files.
"""

import json
import re
from pathlib import Path

RESULTS = Path(__file__).resolve().parent.parent / "results"

COLUMNS = [
    ("openpyxl", "results/extract-openpyxl-default.txt"),
    ("openpyxl data_only", "results/extract-openpyxl-dataonly.txt"),
    ("pandas", "results/extract-pandas-default.txt"),
    ("SheetJS", "results/extract-sheetjs-default.txt"),
    ("SheetJS cellDates", "results/extract-sheetjs-celldates.txt"),
    ("Apache POI", "results/extract-poi-raw.txt"),
    ("POI DataFormatter", "results/extract-poi-formatter.txt"),
]

PROBE_ORDER = [
    "plain_text", "unicode", "integer", "float", "date", "datetime",
    "leading_zero", "bool_true", "bool_false",
    "formula_cached", "formula_nocache",
    "empty_cell", "merged_value", "merged_absorbed", "empty_string",
    "date1904_epoch",
]


def parse_output(path: Path):
    """Return {fixture: {probe: (type, value)}}"""
    data = {"fixture.xlsx": {}, "fixture-1904.xlsx": {}}
    current = "fixture.xlsx"
    if not path.exists():
        return data
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("#"):
            if "1904" in line:
                current = "fixture-1904.xlsx"
            continue
        parts = line.split("|", 3)
        if len(parts) != 4:
            continue
        name, _coord, type_, value = parts
        data[current][name] = (type_, value)
    return data


def main():
    columns = {}
    for label, rel in COLUMNS:
        src = Path(__file__).resolve().parent.parent / rel
        columns[label] = parse_output(src)

    matrix = {}
    for probe in PROBE_ORDER:
        fixture = "fixture-1904.xlsx" if probe == "date1904_epoch" else "fixture.xlsx"
        row = {}
        for label, _ in COLUMNS:
            cell = columns[label][fixture].get(probe)
            row[label] = {"type": cell[0], "value": cell[1]} if cell else None
        matrix[probe] = row

    out = {
        "methodology": {
            "fixture": "results/fixture.xlsx + results/fixture-1904.xlsx, generated deterministically by scripts/make_fixture.py",
            "note": "each cell is the verbatim type/value the library returned for that coordinate, captured from the parser transcripts in results/extract-*.txt",
        },
        "probes": matrix,
    }
    (RESULTS / "extraction-matrix.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print("extraction-matrix.json written")


if __name__ == "__main__":
    main()
