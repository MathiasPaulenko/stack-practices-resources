"""Minimal modern fpdf2 example using the bundled Unicode font."""

from pathlib import Path

from fpdf import FPDF

ROOT = Path(__file__).resolve().parent
FONT_DIR = ROOT / "assets" / "fonts"
OUTPUT_DIR = ROOT / "output"

pdf = FPDF()
pdf.add_font("NotoSC", "", FONT_DIR / "NotoSansSC-Regular.subset.ttf")
pdf.add_font("NotoSC", "B", FONT_DIR / "NotoSansSC-Bold.subset.ttf")
pdf.set_title("Basic fpdf2 PDF")
pdf.add_page()
pdf.set_font("NotoSC", "B", 16)
pdf.cell(0, 10, text="Sales report", new_x="LMARGIN", new_y="NEXT", align="C")
pdf.ln(4)
pdf.set_font("NotoSC", size=12)
pdf.cell(0, 8, text="Customer: Müller GmbH", new_x="LMARGIN", new_y="NEXT")
pdf.cell(0, 8, text="Total revenue: $15,430.00", new_x="LMARGIN", new_y="NEXT")

OUTPUT_DIR.mkdir(exist_ok=True)
pdf.output(OUTPUT_DIR / "basic_fpdf2.pdf")
print(f"Created {OUTPUT_DIR / 'basic_fpdf2.pdf'}")
