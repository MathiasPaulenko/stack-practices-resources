"""Self-contained quickstart printed inline in the recipe."""

import pandas as pd
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

rows = [
    {"name": "Alice", "score": 85, "grade": "B"},
    {"name": "Bob", "score": 92, "grade": "A"},
    {"name": "Charlie", "score": 78, "grade": "C"},
]
df = pd.DataFrame(rows)

with pd.ExcelWriter("quickstart-report.xlsx", engine="openpyxl") as writer:
    df.to_excel(writer, sheet_name="Summary", index=False)
    ws = writer.sheets["Summary"]

    header_fill = PatternFill(start_color="1a56db", end_color="1a56db", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)
    bottom = Border(bottom=Side(style="thin", color="1a56db"))
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.border = bottom
        cell.alignment = Alignment(horizontal="center")

    widths = {"A": 12, "B": 10, "C": 10}
    for column, width in widths.items():
        ws.column_dimensions[column].width = width
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = "A1:C4"

roundtrip = pd.read_excel("quickstart-report.xlsx", sheet_name="Summary", engine="openpyxl")
top = roundtrip.loc[roundtrip["score"].idxmax()]

print("wrote quickstart-report.xlsx")
print(f"read back {len(roundtrip)} rows, {len(roundtrip.columns)} columns")
print(f"top scorer: {top['name']} ({top['score']})")
