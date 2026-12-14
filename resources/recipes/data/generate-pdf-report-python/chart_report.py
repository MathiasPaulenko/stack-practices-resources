"""Embed an in-memory matplotlib chart in a ReportLab PDF."""

import io
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.platypus import Image, SimpleDocTemplate

ROOT = Path(__file__).resolve().parent
DATA_PATH = ROOT / "data" / "orders_report_fixture.csv"
OUTPUT_DIR = ROOT / "output"

orders = pd.read_csv(DATA_PATH)
orders["amount"] = orders["quantity"] * orders["unit_price"]
revenue = orders.groupby("region")["amount"].sum().sort_values(ascending=False)

fig, ax = plt.subplots(figsize=(6.5, 3))
ax.bar(revenue.index, revenue.values, color="#1f6feb")
ax.set_title("Net revenue by region")
ax.set_ylabel("USD")
fig.tight_layout()
chart_buffer = io.BytesIO()
fig.savefig(chart_buffer, format="png", dpi=150)
plt.close(fig)
chart_buffer.seek(0)

OUTPUT_DIR.mkdir(exist_ok=True)
output_path = OUTPUT_DIR / "chart_report.pdf"
doc = SimpleDocTemplate(str(output_path), pagesize=A4, title="Chart report")
doc.build([Image(chart_buffer, width=165 * mm, height=76 * mm)])
print(f"Created {output_path}")
