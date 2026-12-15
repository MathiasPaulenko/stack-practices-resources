"""Write a formatted multi-sheet report from the orders fixture."""

import pandas as pd
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

orders = pd.read_excel(
    "orders.xlsx",
    sheet_name="Orders",
    engine="openpyxl",
    dtype={"order_id": "string"},
)
orders["total"] = orders["quantity"] * orders["unit_price"]
details = orders[orders["total"] >= 30].copy()

with pd.ExcelWriter("sales-report.xlsx", engine="openpyxl") as writer:
    orders.to_excel(writer, sheet_name="Summary", index=False)
    details.to_excel(writer, sheet_name="Details", index=False)

    header_fill = PatternFill(start_color="1a56db", end_color="1a56db", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)
    bottom = Border(bottom=Side(style="thin", color="1a56db"))

    for sheet_name in ("Summary", "Details"):
        ws = writer.sheets[sheet_name]
        for cell in ws[1]:
            cell.fill = header_fill
            cell.font = header_font
            cell.border = bottom
            cell.alignment = Alignment(horizontal="center")
        for column, width in {"A": 12, "B": 20, "C": 18, "D": 10, "E": 12, "F": 13, "G": 18, "H": 12}.items():
            ws.column_dimensions[column].width = width
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions

    summary = writer.sheets["Summary"]
    for row in range(2, summary.max_row + 1):
        summary.cell(row=row, column=5).number_format = "0.00"
        summary.cell(row=row, column=8).number_format = "0.00"

print("wrote sales-report.xlsx")
print("sheets: Summary, Details")
print(f"summary rows: {len(orders)}")
