"""Reproduce the PDF failure modes discussed in the recipe."""

from __future__ import annotations

import io
import json
import warnings
from datetime import UTC, datetime
from pathlib import Path
from xml.sax.saxutils import escape

import matplotlib.pyplot as plt
import pymupdf
from fpdf import FPDF
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parent
FONT_DIR = ROOT / "assets" / "fonts"
OUTPUT_DIR = ROOT / "output" / "failures"
LONG_PRODUCT = "Premium support retainer — multi-line item with verbose customer-facing description"
PRODUCT_RIGHT_X = (15 + 105) * mm
# Fixed creation date so failure-case PDFs are byte-reproducible across runs.
FIXED_CREATION_DATE = datetime(2026, 1, 1, tzinfo=UTC)

pdfmetrics.registerFont(TTFont("NotoSC", str(FONT_DIR / "NotoSansSC-Regular.subset.ttf")))
pdfmetrics.registerFont(TTFont("NotoSC-Bold", str(FONT_DIR / "NotoSansSC-Bold.subset.ttf")))


def build_reportlab_wrap_case(output_path: Path, use_paragraph: bool) -> None:
    styles = getSampleStyleSheet()
    styles["Normal"].fontName = "NotoSC"
    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        title="ReportLab wrapping failure case" if not use_paragraph else "ReportLab wrapping fixed case",
        invariant=True,
    )
    product = Paragraph(escape(LONG_PRODUCT), styles["Normal"]) if use_paragraph else LONG_PRODUCT
    table = Table(
        [["Product", "Qty", "Unit price", "Total"], [product, "3", "$148.62", "$445.86"]],
        colWidths=[105 * mm, 15 * mm, 28 * mm, 32 * mm],
    )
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
    doc.build([table])


def product_text_max_x(pdf_path: Path) -> float:
    tokens = {"Premium", "support", "retainer", "multi-line", "verbose", "customer-facing", "description"}
    doc = pymupdf.open(pdf_path)
    words = doc[0].get_text("words")
    return max((word[2] for word in words if word[4] in tokens), default=0.0)


def fpdf2_core_font_unicode_error() -> str:
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("helvetica", size=12)
    try:
        pdf.cell(0, 10, text="北京精密机械有限公司")
    except Exception as exc:  # the exact exception is the evidence
        return f"{type(exc).__name__}: {ascii(str(exc))}"
    return "no error"


def fpdf2_wide_table_error() -> str:
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("helvetica", size=8)
    try:
        with pdf.table(width=220, col_widths=(50, 50, 50, 50, 20)) as table:
            row = table.row()
            for label in ["a", "b", "c", "d", "e"]:
                row.cell(label)
    except Exception as exc:
        return f"{type(exc).__name__}: {ascii(str(exc))}"
    return "no error"


def txt_deprecation_warning() -> str:
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("helvetica")
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        pdf.cell(0, 10, txt="hello")
    if caught:
        return f"{type(caught[0].message).__name__}: {caught[0].message}"
    return "no warning"


def build_reportlab_too_wide(output_path: Path) -> dict[str, object]:
    doc = SimpleDocTemplate(str(output_path), pagesize=A4, invariant=True)
    table = Table([["left", "right"]], colWidths=[500, 500])
    doc.build([table])
    printable_width = A4[0] - doc.leftMargin - doc.rightMargin
    return {
        "built": output_path.exists(),
        "table_width_pt": 1000,
        "printable_width_pt": round(printable_width, 2),
    }


def chart_png(dpi: int) -> io.BytesIO:
    fig, ax = plt.subplots(figsize=(6, 3))
    ax.plot(range(120), [value * value % 97 for value in range(120)], color="#1f6feb")
    ax.set_title("Unoptimized chart weight test")
    fig.tight_layout()
    buffer = io.BytesIO()
    fig.savefig(buffer, format="png", dpi=dpi)
    plt.close(fig)
    buffer.seek(0)
    return buffer


def build_chart_size_case(output_path: Path, dpi: int) -> None:
    pdf = FPDF()
    pdf.set_creation_date(FIXED_CREATION_DATE)
    pdf.add_page()
    pdf.set_font("helvetica", size=12)
    pdf.cell(0, 8, f"Chart embedded at {dpi} DPI", new_x="LMARGIN", new_y="NEXT")
    pdf.image(chart_png(dpi), w=170)
    pdf.output(output_path)


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    raw_path = OUTPUT_DIR / "reportlab_raw_string_overflow.pdf"
    fixed_path = OUTPUT_DIR / "reportlab_paragraph_wrap.pdf"
    build_reportlab_wrap_case(raw_path, use_paragraph=False)
    build_reportlab_wrap_case(fixed_path, use_paragraph=True)
    raw_max_x = product_text_max_x(raw_path)
    fixed_max_x = product_text_max_x(fixed_path)

    wide_path = OUTPUT_DIR / "reportlab_too_wide_table.pdf"
    wide_result = build_reportlab_too_wide(wide_path)

    dpi_paths = {}
    dpi_sizes = {}
    for dpi in [150, 300]:
        path = OUTPUT_DIR / f"fpdf2_chart_{dpi}dpi.pdf"
        build_chart_size_case(path, dpi)
        dpi_paths[dpi] = path
        dpi_sizes[dpi] = path.stat().st_size

    payload = {
        "reportlab_plain_string": {
            "file": str(raw_path.relative_to(ROOT)),
            "product_text_max_x_pt": round(raw_max_x, 2),
            "product_column_right_edge_pt": round(PRODUCT_RIGHT_X, 2),
            "overflow_reproduced": raw_max_x > PRODUCT_RIGHT_X,
        },
        "reportlab_paragraph_fix": {
            "file": str(fixed_path.relative_to(ROOT)),
            "product_text_max_x_pt": round(fixed_max_x, 2),
            "product_column_right_edge_pt": round(PRODUCT_RIGHT_X, 2),
            "stays_inside_column": fixed_max_x <= PRODUCT_RIGHT_X,
        },
        "fpdf2_core_font_unicode_error": fpdf2_core_font_unicode_error(),
        "fpdf2_wide_table_error": fpdf2_wide_table_error(),
        "fpdf2_txt_deprecation_warning": txt_deprecation_warning(),
        "reportlab_too_wide_table": {
            **wide_result,
            "file": str(wide_path.relative_to(ROOT)),
        },
        "embedded_chart_file_size": {
            "dpi150_bytes": dpi_sizes[150],
            "dpi300_bytes": dpi_sizes[300],
            "ratio_300_to_150": round(dpi_sizes[300] / dpi_sizes[150], 2),
        },
    }
    output_json = OUTPUT_DIR / "failure_modes.json"
    output_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    transcript = "\n".join(
        [
            f"reportlab_plain_string_overflow={payload['reportlab_plain_string']['overflow_reproduced']} max_x={raw_max_x:.2f}pt column_edge={PRODUCT_RIGHT_X:.2f}pt",
            f"reportlab_paragraph_stays_inside={payload['reportlab_paragraph_fix']['stays_inside_column']} max_x={fixed_max_x:.2f}pt column_edge={PRODUCT_RIGHT_X:.2f}pt",
            f"fpdf2_core_font_unicode_error={payload['fpdf2_core_font_unicode_error']}",
            f"fpdf2_wide_table_error={payload['fpdf2_wide_table_error']}",
            f"fpdf2_txt_deprecation_warning={payload['fpdf2_txt_deprecation_warning']}",
            f"reportlab_too_wide_table_built={wide_result['built']} table_width={wide_result['table_width_pt']}pt printable_width={wide_result['printable_width_pt']}pt",
            f"embedded_chart_size dpi150={dpi_sizes[150]} bytes dpi300={dpi_sizes[300]} bytes ratio={payload['embedded_chart_file_size']['ratio_300_to_150']}",
        ]
    ) + "\n"
    (OUTPUT_DIR / "failure_modes.txt").write_text(transcript, encoding="utf-8")
    print(transcript, end="")


if __name__ == "__main__":
    main()
