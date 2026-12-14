"""Generate a validated operations revenue PDF with fpdf2."""

from __future__ import annotations

import argparse
import io
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from fpdf import FPDF
from fpdf.fonts import FontFace

ROOT = Path(__file__).resolve().parent
DATA_PATH = ROOT / "data" / "orders_report_fixture.csv"
FONT_DIR = ROOT / "assets" / "fonts"
TITLE = "Operations revenue report - Q3 2026"
# Fixed creation date so the harness outputs are byte-reproducible across runs.
FIXED_CREATION_DATE = datetime(2026, 1, 1, tzinfo=timezone.utc)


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


class ReportPDF(FPDF):
    def footer(self) -> None:
        self.set_y(-14)
        self.set_font("NotoSC", size=8)
        self.set_text_color(90)
        self.cell(140, 6, TITLE, align="L")
        self.cell(50, 6, f"Page {self.page_no()} of {{nb}}", align="R")


def sorted_rows(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    return sorted(rows, key=lambda row: (row["region"], row["order_date"], row["order_id"]))


def add_table(pdf: FPDF, rows: list[dict[str, str]]) -> None:
    header = ["Order", "Region", "Customer", "Product", "Qty", "Amount"]
    totals = totals_by_region(rows)
    subtotal_style = FontFace(emphasis="B", fill_color=(221, 244, 255))
    total_style = FontFace(emphasis="B", color=255, fill_color=(36, 41, 47))

    with pdf.table(
        width=pdf.epw,
        col_widths=(18, 18, 32, 82, 10, 30),
        line_height=4.8,
        padding=1,
        headings_style=FontFace(emphasis="B", color=255, fill_color=(36, 41, 47)),
        cell_fill_color=(246, 248, 250),
        cell_fill_mode="ROWS",
        text_align="LEFT",
        repeat_headings=1,
    ) as table:
        heading = table.row()
        for label in header:
            heading.cell(label, align="CENTER" if label in {"Qty", "Amount"} else "LEFT")

        current_region = None
        for row in sorted_rows(rows):
            if current_region is not None and row["region"] != current_region:
                subtotal = table.row()
                subtotal.cell(f"{current_region} subtotal", colspan=4, style=subtotal_style)
                subtotal.cell(str(int(totals[current_region]["quantity"])), align="CENTER", style=subtotal_style)
                subtotal.cell(money(totals[current_region]["amount"]), align="RIGHT", style=subtotal_style)

            current_region = row["region"]
            line = table.row()
            line.cell(row["order_id"])
            line.cell(row["region"])
            line.cell(row["customer"])
            line.cell(row["product"])
            line.cell(row["quantity"], align="CENTER")
            line.cell(money(amount_for(row)), align="RIGHT")

        if current_region is not None:
            subtotal = table.row()
            subtotal.cell(f"{current_region} subtotal", colspan=4, style=subtotal_style)
            subtotal.cell(str(int(totals[current_region]["quantity"])), align="CENTER", style=subtotal_style)
            subtotal.cell(money(totals[current_region]["amount"]), align="RIGHT", style=subtotal_style)

        total_amount = sum(amount_for(row) for row in rows)
        total_quantity = sum(Decimal(row["quantity"]) for row in rows)
        total = table.row()
        total.cell("Grand total", colspan=4, style=total_style)
        total.cell(str(int(total_quantity)), align="CENTER", style=total_style)
        total.cell(money(total_amount), align="RIGHT", style=total_style)


def build_pdf(rows: list[dict[str, str]], output_path: Path) -> None:
    pdf = ReportPDF()
    pdf.set_creation_date(FIXED_CREATION_DATE)
    pdf.alias_nb_pages()
    pdf.set_margins(10, 10, 10)
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.add_font("NotoSC", "", FONT_DIR / "NotoSansSC-Regular.subset.ttf")
    pdf.add_font("NotoSC", "B", FONT_DIR / "NotoSansSC-Bold.subset.ttf")
    pdf.set_title(TITLE)
    pdf.set_author("StackPractices companion harness")
    pdf.set_subject("Validated fpdf2 operations revenue report")
    pdf.set_creator("generate_report_fpdf2.py")

    pdf.add_page()
    pdf.set_font("NotoSC", "B", 16)
    pdf.cell(0, 9, TITLE, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("NotoSC", "", 9)
    pdf.cell(0, 5, "Generated from data/orders_report_fixture.csv", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    total = sum(amount_for(row) for row in rows)
    totals = totals_by_region(rows)
    top_region = max(totals, key=lambda region: totals[region]["amount"])
    summary = (
        f"{len(rows)} orders | net revenue {money(total)} | "
        f"top region {top_region} ({money(totals[top_region]['amount'])})"
    )
    pdf.set_font("NotoSC", size=10)
    pdf.multi_cell(0, 6, summary)
    pdf.ln(1)
    pdf.image(chart_png(rows), w=170)
    pdf.ln(2)
    pdf.set_font("NotoSC", size=8)
    add_table(pdf, rows)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(output_path)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT / "output" / "fpdf2_report.pdf")
    args = parser.parse_args()
    rows = load_orders()
    build_pdf(rows, args.output)
    print(f"Created {args.output}")


if __name__ == "__main__":
    main()
