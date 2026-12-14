"""Generate a batch of one-page invoice PDFs with either fpdf2 or ReportLab.

The script writes to a temporary directory by default so benchmark runs do not
leave hundreds of files behind. Use --output-dir when you want to inspect the
PDFs.
"""

from __future__ import annotations

import argparse
import re
import tempfile
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from xml.sax.saxutils import escape

import pandas as pd
from fpdf import FPDF
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parent
DATA_PATH = ROOT / "data" / "orders_report_fixture.csv"
FONT_DIR = ROOT / "assets" / "fonts"
# Fixed creation date so batch outputs are byte-reproducible across runs.
FIXED_CREATION_DATE = datetime(2026, 1, 1, tzinfo=timezone.utc)

pdfmetrics.registerFont(TTFont("NotoSC", str(FONT_DIR / "NotoSansSC-Regular.subset.ttf")))
pdfmetrics.registerFont(TTFont("NotoSC-Bold", str(FONT_DIR / "NotoSansSC-Bold.subset.ttf")))


def load_orders() -> list[dict[str, str]]:
    return pd.read_csv(DATA_PATH, dtype=str).to_dict("records")


def amount_for(row: dict[str, str]) -> Decimal:
    return Decimal(row["quantity"]) * Decimal(row["unit_price"])


def money(value: Decimal) -> str:
    sign = "-" if value < 0 else ""
    return f"{sign}${abs(value):,.2f}"


def safe_stem(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "-", value).strip("-")


def build_fpdf2_invoice(row: dict[str, str], number: int, output_path: Path) -> None:
    pdf = FPDF()
    pdf.set_creation_date(FIXED_CREATION_DATE)
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_font("NotoSC", "", FONT_DIR / "NotoSansSC-Regular.subset.ttf")
    pdf.add_font("NotoSC", "B", FONT_DIR / "NotoSansSC-Bold.subset.ttf")
    pdf.set_title(f"Invoice INV-{number:04d}")
    pdf.add_page()
    pdf.set_font("NotoSC", "B", 16)
    pdf.cell(0, 10, f"Invoice INV-{number:04d}", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("NotoSC", size=10)
    pdf.cell(0, 6, f"Order: {row['order_id']}  Date: {row['order_date']}", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 6, f"Customer: {row['customer']}  Region: {row['region']}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    with pdf.table(width=pdf.epw, col_widths=(105, 20, 30, 35), line_height=6, padding=1.5) as table:
        header = table.row()
        for label in ["Product", "Qty", "Unit price", "Total"]:
            header.cell(label)
        line = table.row()
        line.cell(row["product"])
        line.cell(row["quantity"], align="CENTER")
        line.cell(money(Decimal(row["unit_price"])), align="RIGHT")
        line.cell(money(amount_for(row)), align="RIGHT")

    pdf.output(output_path)


def build_reportlab_invoice(row: dict[str, str], number: int, output_path: Path) -> None:
    styles = getSampleStyleSheet()
    styles["Title"].fontName = "NotoSC-Bold"
    styles["Normal"].fontName = "NotoSC"
    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        title=f"Invoice INV-{number:04d}",
        invariant=True,
    )
    data = [
        ["Product", "Qty", "Unit price", "Total"],
        [
            Paragraph(escape(row["product"]), styles["Normal"]),
            row["quantity"],
            money(Decimal(row["unit_price"])),
            money(amount_for(row)),
        ],
    ]
    table = Table(data, colWidths=[105 * mm, 15 * mm, 28 * mm, 32 * mm])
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
    story = [
        Paragraph(f"Invoice INV-{number:04d}", styles["Title"]),
        Spacer(1, 4 * mm),
        Paragraph(f"Order: {row['order_id']}  Date: {row['order_date']}", styles["Normal"]),
        Paragraph(f"Customer: {row['customer']}  Region: {row['region']}", styles["Normal"]),
        Spacer(1, 5 * mm),
        table,
    ]
    doc.build(story)


def invoice_builder(engine: str):
    if engine == "fpdf2":
        return build_fpdf2_invoice
    if engine == "reportlab":
        return build_reportlab_invoice
    raise ValueError(f"Unknown engine: {engine}")


def generate_batch(engine: str, count: int, output_dir: Path) -> tuple[int, int]:
    rows = load_orders()
    build = invoice_builder(engine)
    output_dir.mkdir(parents=True, exist_ok=True)
    total_bytes = 0

    for index in range(count):
        row = rows[index % len(rows)]
        filename = f"invoice_{index + 1:04d}_{safe_stem(row['order_id'])}.pdf"
        output_path = output_dir / filename
        build(row, index + 1, output_path)
        total_bytes += output_path.stat().st_size

    return count, total_bytes


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--engine", choices=["fpdf2", "reportlab"], required=True)
    parser.add_argument("--count", type=int, default=100)
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()

    if args.output_dir is None:
        with tempfile.TemporaryDirectory(prefix="pdf-invoice-batch-") as temporary:
            count, total_bytes = generate_batch(args.engine, args.count, Path(temporary))
    else:
        count, total_bytes = generate_batch(args.engine, args.count, args.output_dir)

    print(f"engine={args.engine} invoices={count} bytes={total_bytes}")


if __name__ == "__main__":
    main()
