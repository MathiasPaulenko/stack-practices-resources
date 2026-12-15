"""Render lab workbooks to PNG through real Excel, for visual evidence.

Evidence-generation script: requires Windows with Microsoft Excel installed.
Excel opens each workbook read-only, prints each sheet to PDF, then PyMuPDF
rasterizes the pages and PIL trims the paper margins. Nothing is simulated:
the pixels are whatever Excel's own print engine produced.
"""

import json
import sys
import time
from pathlib import Path

import pymupdf as fitz
import pythoncom
import win32com.client
from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
RENDER_DIR = RESULTS / "renders"
PDF_DIR = RENDER_DIR / "pdf"

WORKBOOKS = [
    "quickstart-report.xlsx",
    "sales-report.xlsx",
    "append-base.xlsx",
    "append-openpyxl.xlsx",
    "append-pandas.xlsx",
]

XL_TYPE_PDF = 0
XL_QUALITY_STANDARD = 0
DPI_SCALE = 3
TRIM_PADDING_PX = 24


def export_pdf(excel, workbook_path: Path, pdf_path: Path) -> None:
    workbook = excel.Workbooks.Open(str(workbook_path), ReadOnly=True, UpdateLinks=0)
    try:
        for sheet in workbook.Worksheets:
            sheet.PageSetup.PrintGridlines = True
            sheet.PageSetup.Zoom = False
            sheet.PageSetup.FitToPagesWide = 1
            sheet.PageSetup.FitToPagesTall = 1
        workbook.ExportAsFixedFormat(XL_TYPE_PDF, str(pdf_path), XL_QUALITY_STANDARD)
    finally:
        workbook.Close(SaveChanges=False)


def rasterize_pdf(pdf_path: Path, stem: str) -> list[dict]:
    document = fitz.open(pdf_path)
    pages = []
    for index, page in enumerate(document, start=1):
        pixmap = page.get_pixmap(matrix=fitz.Matrix(DPI_SCALE, DPI_SCALE), alpha=False)
        png_path = RENDER_DIR / f"{stem}-p{index}.png"
        pixmap.save(png_path)
        trimmed = trim_margins(png_path)
        pages.append(
            {
                "page": index,
                "file": png_path.name,
                "width": trimmed[0],
                "height": trimmed[1],
            }
        )
    document.close()
    return pages


def trim_margins(png_path: Path) -> tuple[int, int]:
    image = Image.open(png_path).convert("RGB")
    background = Image.new("RGB", image.size, (255, 255, 255))
    difference = ImageChops.difference(image, background)
    bbox = difference.getbbox()
    if bbox:
        left = max(bbox[0] - TRIM_PADDING_PX, 0)
        top = max(bbox[1] - TRIM_PADDING_PX, 0)
        right = min(bbox[2] + TRIM_PADDING_PX, image.width)
        bottom = min(bbox[3] + TRIM_PADDING_PX, image.height)
        image = image.crop((left, top, right, bottom))
    image.save(png_path, optimize=True)
    return image.size


def main() -> None:
    RENDER_DIR.mkdir(parents=True, exist_ok=True)
    PDF_DIR.mkdir(parents=True, exist_ok=True)

    pythoncom.CoInitialize()
    excel = win32com.client.DispatchEx("Excel.Application")
    excel.Visible = False
    excel.DisplayAlerts = False

    manifest = {"workbooks": {}, "excel_version": excel.Version}
    try:
        for name in WORKBOOKS:
            workbook_path = RESULTS / name
            if not workbook_path.exists():
                print(f"skip {name}: not found", file=sys.stderr)
                continue
            pdf_path = PDF_DIR / f"{workbook_path.stem}.pdf"
            export_pdf(excel, workbook_path, pdf_path)
            pages = rasterize_pdf(pdf_path, workbook_path.stem)
            manifest["workbooks"][name] = {
                "pdf": f"pdf/{pdf_path.name}",
                "pages": pages,
            }
            print(f"{name}: {len(pages)} page(s) rendered")
    finally:
        excel.Quit()
        pythoncom.CoUninitialize()

    manifest["rendered_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    (RENDER_DIR / "render-manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )
    print(f"wrote {RENDER_DIR / 'render-manifest.json'}")


if __name__ == "__main__":
    main()
