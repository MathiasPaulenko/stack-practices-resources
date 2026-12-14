"""ReportLab footer example with 'Page X of Y' numbering."""

from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate

ROOT = Path(__file__).resolve().parent
FONT_DIR = ROOT / "assets" / "fonts"
OUTPUT_DIR = ROOT / "output"

pdfmetrics.registerFont(TTFont("NotoSC", str(FONT_DIR / "NotoSansSC-Regular.subset.ttf")))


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
            self.setFont("NotoSC", 8)
            self.drawString(15 * mm, 10 * mm, "StackPractices report")
            self.drawRightString(A4[0] - 15 * mm, 10 * mm, f"Page {self._pageNumber} of {page_count}")
            super().showPage()
        super().save()


OUTPUT_DIR.mkdir(exist_ok=True)
output_path = OUTPUT_DIR / "header_footer.pdf"
styles = getSampleStyleSheet()
story = [Paragraph("First page", styles["Title"]), PageBreak(), Paragraph("Second page", styles["Title"])]
doc = SimpleDocTemplate(str(output_path), pagesize=A4, title="Header and footer example")
doc.build(story, canvasmaker=NumberedCanvas)
print(f"Created {output_path}")
