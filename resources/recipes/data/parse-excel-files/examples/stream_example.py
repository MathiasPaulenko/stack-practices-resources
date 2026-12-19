from openpyxl import load_workbook

# read_only streams rows instead of materializing every cell object
wb = load_workbook("big.xlsx", read_only=True, data_only=True)
ws = wb.active

count = 0
for row in ws.iter_rows(values_only=True):
    count += 1  # replace with your row handler

wb.close()  # required in read_only mode: releases the file handle
print(f"streamed {count} rows")
