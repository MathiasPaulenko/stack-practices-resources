"""Minimal copyable example: stream rows from a large workbook."""

from openpyxl import load_workbook

wb = load_workbook("bench-input.xlsx", read_only=True, data_only=True)
ws = wb["Data"]

count = 0
for row in ws.iter_rows(values_only=True):
    count += 1

wb.close()
print(f"streamed {count - 1} data rows from bench-input.xlsx")
