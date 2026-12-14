"""Small styled ReportLab example using the bundled Unicode font."""

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parent
FONT_DIR = ROOT / "assets" / "fonts"
OUTPUT_DIR = ROOT / "output"

pdfmetrics.registerFont(TTFont("NotoSC", str(FONT_DIR / "NotoSansSC-Regular.subset.ttf")))
pdfmetrics.registerFont(TTFont("NotoSC-Bold", str(FONT_DIR / "NotoSansSC-Bold.subset.ttf")))

styles = getSampleStyleSheet()
title_style = ParagraphStyle(
    "ReportTitle",
    parent=styles["Title"],
    fontName="NotoSC-Bold",
    fontSize=16,
    textColor=colors.HexColor("#1f6feb"),
)
body_style = ParagraphStyle("ReportBody", parent=styles["Normal"], fontName="NotoSC", fontSize=10)

data = [
    ["Region", "Orders", "Revenue"],
    ["North", "82", "$16,048.10"],
    ["South", "65", "$12,286.14"],
    ["East", "100", "$16,117.22"],
]
table = Table(data, colWidths=[70 * mm, 30 * mm, 45 * mm])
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
output_path = OUTPUT_DIR / "styled_reportlab.pdf"
doc = SimpleDocTemplate(str(output_path), pagesize=A4, title="Styled ReportLab PDF")
doc.build(
    [
        Paragraph("Monthly sales report", title_style),
        Spacer(1, 4 * mm),
        Paragraph("Unicode customer example: Müller GmbH", body_style),
        Spacer(1, 4 * mm),
        table,
    ]
)
print(f"Created {output_path}")
