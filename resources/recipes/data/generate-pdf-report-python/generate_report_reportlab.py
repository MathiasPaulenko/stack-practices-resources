"""Generate the same operations revenue PDF with ReportLab."""

from __future__ import annotations

import argparse
import io
from collections import defaultdict
from decimal import Decimal
from pathlib import Path
from xml.sax.saxutils import escape

import matplotlib.pyplot as plt
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parent
DATA_PATH = ROOT / "data" / "orders_report_fixture.csv"
FONT_DIR = ROOT / "assets" / "fonts"
TITLE = "Operations revenue report - Q3 2026"

pdfmetrics.registerFont(TTFont("NotoSC", str(FONT_DIR / "NotoSansSC-Regular.subset.ttf")))
pdfmetrics.registerFont(TTFont("NotoSC-Bold", str(FONT_DIR / "NotoSansSC-Bold.subset.ttf")))


def load_orders(path: Path = DATA_PATH) -> list[dict[str, str]]:
    return pd.read_csv(path, dtype=str).to_dict("records")


def amount_for(row: dict[str, str]) -> Decimal:
    return Decimal(row["quantity"]) * Decimal(row["unit_price"])


def money(value: Decimal) -> str:
    sign = "-" if value < 0 else ""
    return f"{sign}${abs(value):,.2f}"


def totals_by_region(rows: list[dict[str, str]]) -> dict[str, dict[str, Decimal]]:
    totals: dict[str, dict[str, Decimal]] = defaultdict(
        lambda: {"quantity": Decimal(0), "amount": Decimal(0)}
    )
    for row in rows:
        totals[row["region"]]["quantity"] += Decimal(row["quantity"])
        totals[row["region"]]["amount"] += amount_for(row)
    return dict(totals)


def chart_png(rows: list[dict[str, str]]) -> io.BytesIO:
    totals = totals_by_region(rows)
    regions = sorted(totals, key=lambda region: totals[region]["amount"], reverse=True)
    values = [float(totals[region]["amount"]) for region in regions]

    fig, ax = plt.subplots(figsize=(6.8, 2.7))
    ax.bar(regions, values, color="#1f6feb")
    ax.set_title("Net revenue by region")
    ax.set_ylabel("USD")
    ax.spines[["top", "right"]].set_visible(False)
    ax.yaxis.set_major_formatter(lambda value, _: f"${value / 1000:.0f}k")
    fig.tight_layout()

    buffer = io.BytesIO()
    fig.savefig(buffer, format="png", dpi=150)
    plt.close(fig)
    buffer.seek(0)
    return buffer


class NumberedCanvas(canvas.Canvas):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        page_count = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_footer(page_count)
            super().showPage()
        super().save()

    def draw_footer(self, page_count: int) -> None:
        self.saveState()
        self.setFont("NotoSC", 8)
        self.setFillColor(colors.HexColor("#5a5a5a"))
        self.drawString(10 * mm, 9 * mm, TITLE)
        self.drawRightString(A4[0] - 10 * mm, 9 * mm, f"Page {self._pageNumber} of {page_count}")
        self.restoreState()


def sorted_rows(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    return sorted(rows, key=lambda row: (row["region"], row["order_date"], row["order_id"]))


def para(text: str, style: ParagraphStyle) -> Paragraph:
    return Paragraph(escape(text), style)


def build_detail_table(rows: list[dict[str, str]], small: ParagraphStyle) -> Table:
    header = ["Order", "Region", "Customer", "Product", "Qty", "Amount"]
    data: list[list[object]] = [header]
    style_commands = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#24292f")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "NotoSC-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 7.4),
        ("ALIGN", (4, 0), (5, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#c8d0d8")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f6f8fa")]),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ("TOPPADDING", (0, 0), (-1, -1), 2.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
    ]
    totals = totals_by_region(rows)
    current_region = None

    def append_subtotal(region: str) -> None:
        row_index = len(data)
        data.append([
            f"{region} subtotal",
            "",
            "",
            "",
            str(int(totals[region]["quantity"])),
            money(totals[region]["amount"]),
        ])
        style_commands.extend([
            ("SPAN", (0, row_index), (3, row_index)),
            ("BACKGROUND", (0, row_index), (-1, row_index), colors.HexColor("#ddf4ff")),
            ("FONTNAME", (0, row_index), (-1, row_index), "NotoSC-Bold"),
        ])

    for row in sorted_rows(rows):
        if current_region is not None and row["region"] != current_region:
            append_subtotal(current_region)
        current_region = row["region"]
        data.append([
            row["order_id"],
            row["region"],
            para(row["customer"], small),
            para(row["product"], small),
            row["quantity"],
            money(amount_for(row)),
        ])

    if current_region is not None:
        append_subtotal(current_region)

    total_amount = sum(amount_for(row) for row in rows)
    total_quantity = sum(Decimal(row["quantity"]) for row in rows)
    total_index = len(data)
    data.append(["Grand total", "", "", "", str(int(total_quantity)), money(total_amount)])
    style_commands.extend([
        ("SPAN", (0, total_index), (3, total_index)),
        ("BACKGROUND", (0, total_index), (-1, total_index), colors.HexColor("#24292f")),
        ("TEXTCOLOR", (0, total_index), (-1, total_index), colors.white),
        ("FONTNAME", (0, total_index), (-1, total_index), "NotoSC-Bold"),
    ])

    widths = [17 * mm, 17 * mm, 30 * mm, 86 * mm, 10 * mm, 30 * mm]
    return Table(data, colWidths=widths, repeatRows=1, style=TableStyle(style_commands))


def build_pdf(rows: list[dict[str, str]], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        leftMargin=10 * mm,
        rightMargin=10 * mm,
        topMargin=12 * mm,
        bottomMargin=18 * mm,
        title=TITLE,
        author="StackPractices companion harness",
        subject="Validated ReportLab operations revenue report",
        creator="generate_report_reportlab.py",
        # Invariant mode pins timestamps so harness outputs are byte-reproducible.
        invariant=True,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Title"],
        fontName="NotoSC-Bold",
        fontSize=16,
        leading=19,
        spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "ReportBody",
        parent=styles["BodyText"],
        fontName="NotoSC",
        fontSize=9,
        leading=12,
    )
    small_style = ParagraphStyle(
        "TableCell",
        parent=styles["BodyText"],
        fontName="NotoSC",
        fontSize=7.4,
        leading=8.7,
    )

    total = sum(amount_for(row) for row in rows)
    totals = totals_by_region(rows)
    top_region = max(totals, key=lambda region: totals[region]["amount"])
    summary = (
        f"{len(rows)} orders | net revenue {money(total)} | "
        f"top region {top_region} ({money(totals[top_region]['amount'])})"
    )

    story = [
        Paragraph(escape(TITLE), title_style),
        Paragraph("Generated from data/orders_report_fixture.csv", body_style),
        Spacer(1, 2 * mm),
        Paragraph(escape(summary), body_style),
        Spacer(1, 2 * mm),
        Image(chart_png(rows), width=165 * mm, height=65 * mm),
        Spacer(1, 2 * mm),
        build_detail_table(rows, small_style),
    ]
    doc.build(story, canvasmaker=NumberedCanvas)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT / "output" / "reportlab_report.pdf")
    args = parser.parse_args()
    rows = load_orders()
    build_pdf(rows, args.output)
    print(f"Created {args.output}")


if __name__ == "__main__":
    main()
