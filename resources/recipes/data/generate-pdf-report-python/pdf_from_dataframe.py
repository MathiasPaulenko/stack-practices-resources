"""Render a pandas DataFrame summary to a ReportLab table."""

from pathlib import Path

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle

ROOT = Path(__file__).resolve().parent
DATA_PATH = ROOT / "data" / "orders_report_fixture.csv"
FONT_DIR = ROOT / "assets" / "fonts"
OUTPUT_DIR = ROOT / "output"

pdfmetrics.registerFont(TTFont("NotoSC", str(FONT_DIR / "NotoSansSC-Regular.subset.ttf")))
pdfmetrics.registerFont(TTFont("NotoSC-Bold", str(FONT_DIR / "NotoSansSC-Bold.subset.ttf")))

orders = pd.read_csv(DATA_PATH)
orders["amount"] = orders["quantity"] * orders["unit_price"]
summary = (
    orders.groupby("region", as_index=False)
    .agg(orders_count=("order_id", "count"), revenue=("amount", "sum"))
    .sort_values("revenue", ascending=False)
)

table_data = [["Region", "Orders", "Revenue"]]
for row in summary.itertuples(index=False):
    table_data.append([row.region, str(row.orders_count), f"${row.revenue:,.2f}"])

table = Table(table_data, colWidths=[60 * mm, 30 * mm, 45 * mm], repeatRows=1)
table.setStyle(
    TableStyle(
        [
            ("FONTNAME", (0, 0), (-1, 0), "NotoSC-Bold"),
            ("FONTNAME", (0, 1), (-1, -1), "NotoSC"),
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#24292f")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#c8d0d8")),
            ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ]
    )
)

OUTPUT_DIR.mkdir(exist_ok=True)
output_path = OUTPUT_DIR / "dataframe_summary.pdf"
doc = SimpleDocTemplate(str(output_path), pagesize=A4, title="DataFrame PDF summary")
doc.build([table])
print(f"Created {output_path}")
