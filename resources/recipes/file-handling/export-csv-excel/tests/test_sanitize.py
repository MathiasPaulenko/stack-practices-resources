"""Round-trip and prefix-matrix tests for the sanitization modes.

Run: python tests/test_sanitize.py
The output is evidence — it shows exactly what changes in the data when
you pick spreadsheet mode, which is why the mode choice is a contract
decision and not a filter you sprinkle everywhere.
"""
import csv
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "python"))
from sanitize import sanitize_cell, sanitize_row, is_dangerous, DANGEROUS_PREFIXES

FAILURES = []


def check(name: str, condition: bool, detail: str = "") -> None:
    status = "ok" if condition else "FAIL"
    print(f"[{status}] {name}" + (f" — {detail}" if detail and not condition else ""))
    if not condition:
        FAILURES.append(name)


def write_and_parse(rows, mode):
    """Write rows through csv.writer after sanitizing, parse back, return rows."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerows(sanitize_row(r, mode) for r in rows)
    buf.seek(0)
    return list(csv.reader(io.StringIO(buf.getvalue(), newline=""))), buf.getvalue()


print("== prefix matrix: every OWASP dangerous start is caught ==")
samples = ["=1+1", "+1+1", "-1+1", "@SUM(A1)", "\t=1+1", "\r=1+1", "\n=1+1", "＝1+1", "＋1+1", "－1+1", "＠1+1"]
for s in samples:
    check(f"detects {s[:6]!r}", is_dangerous(s))

print("\n== safe values pass through untouched ==")
safe = ["Ada", "-5 is fine as a number inside text? no - it starts with -", "", "123", " leading space =safe"]
# numbers stored as numbers are never dangerous — only strings are checked
check("negative number object untouched", sanitize_cell(-5) == -5)
check("empty string untouched", sanitize_cell("", "spreadsheet") == "")
check("normal text untouched", sanitize_cell("Ada Lovelace", "spreadsheet") == "Ada Lovelace")
check("leading space before = is not a formula start", sanitize_cell(" =1+1", "spreadsheet") == " =1+1")

print("\n== machine mode is byte-identical ==")
rows = [[1, "=HYPERLINK-ish benign", "multi\nline", 'quote "inside"', None, -5]]
parsed, raw = write_and_parse(rows, "machine")
original_strings = [["" if v is None else str(v) for v in row] for row in rows]
# csv round-trip stringifies everything; compare against stringified input
check("machine mode round-trips exact data", parsed == [["" if v is None else str(v) for v in row] for row in rows],
      detail=f"got {parsed}")

print("\n== spreadsheet mode: dangerous cells gain a leading tab ==")
parsed, raw = write_and_parse(rows, "spreadsheet")
check("dangerous cell is tab-prefixed after round-trip", parsed[0][1] == "\t=HYPERLINK-ish benign")
check("safe cell in same row unchanged", parsed[0][2] == "multi\nline")
expected = [
    ["" if v is None else ("\t" + str(v) if is_dangerous(v) else str(v)) for v in row]
    for row in rows
]
check("spreadsheet output matches exact expectation cell by cell", parsed == expected,
      detail=f"got {parsed} want {expected}")

print("\n== the trade-off, demonstrated ==")
value = "=1+1"
out = sanitize_cell(value, "spreadsheet")
check("spreadsheet output differs from input (this is the price)", out != value)
check("machine output is identical (no protection, no corruption)", sanitize_cell(value, "machine") == value)

if FAILURES:
    print(f"\n{len(FAILURES)} FAILURES: {FAILURES}")
    sys.exit(1)
print("\nall checks passed")
