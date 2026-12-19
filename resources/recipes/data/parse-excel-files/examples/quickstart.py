import sys

from openpyxl import load_workbook

# Windows consoles and pipes are cp1252 before Python 3.15 — printing the
# unicode rows raises UnicodeEncodeError unless stdout is reconfigured first
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

wb = load_workbook("data.xlsx")
ws = wb.active

for row in ws.iter_rows(min_row=2, values_only=True):
    print(row)

wb.close()
