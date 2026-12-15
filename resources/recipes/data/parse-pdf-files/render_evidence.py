"""Render the visual evidence for the parse-pdf-files recipe.

Two claims on the page are about pixels, not text, so inline output cannot
certify them:

1. broken-encoding-cid.pdf RENDERS perfectly while every Python/Node library
   extracts garbage — the render is the only way to show the paradox.
2. pdfplumber's default table strategy looks for ruling lines: on the bordered
   invoice it finds the grid, on the borderless one it finds nothing, and the
   text strategy reconstructs cells from alignment alone. debug_tablefinder()
   draws exactly what the detector sees — red edges, blue intersections,
   shaded cells.

Outputs go to results/renders/. Run: python render_evidence.py
"""

from pathlib import Path

import pdfplumber
import pymupdf
from PIL import Image

HERE = Path(__file__).parent
CORPUS = HERE / "corpus"
OUT = HERE / "results" / "renders"

RESOLUTION = 100  # dpi for rasterization
# Band containing the invoice table in the fpdf2-generated fixtures, in pixels
# at RESOLUTION dpi (measured on the rendered pages).
TABLE_BAND = (30, 70, 810, 222)


def trim(im: Image.Image, margin: int = 6) -> Image.Image:
    """Trim uniform white margins so the asset shows content, not paper."""
    gray = im.convert("L")
    bbox = gray.point(lambda p: 0 if p > 245 else 255).getbbox()
    if not bbox:
        return im
    left = max(0, bbox[0] - margin)
    top = max(0, bbox[1] - margin)
    right = min(im.width, bbox[2] + margin)
    bottom = min(im.height, bbox[3] + margin)
    return im.crop((left, top, right, bottom))


def render_broken_encoding() -> Path:
    doc = pymupdf.open(CORPUS / "broken-encoding-cid.pdf")
    pix = doc[0].get_pixmap(dpi=RESOLUTION)
    doc.close()
    im = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    out = OUT / "broken-encoding-render.png"
    trim(im).save(out, optimize=True)
    return out


def tablefinder_panel(pdf_path: Path, settings: dict | None) -> Image.Image:
    with pdfplumber.open(pdf_path) as pdf:
        page = pdf.pages[0]
        im = page.to_image(resolution=RESOLUTION)
        if settings:
            im.debug_tablefinder(table_settings=settings)
        else:
            im.debug_tablefinder()
        return im.annotated.convert("RGB").crop(TABLE_BAND)


def render_tablefinder_composite() -> Path:
    panels = [
        tablefinder_panel(CORPUS / "invoice-bordered-table.pdf", None),
        tablefinder_panel(CORPUS / "borderless-table.pdf", None),
        tablefinder_panel(
            CORPUS / "borderless-table.pdf",
            {"vertical_strategy": "text", "horizontal_strategy": "text"},
        ),
    ]
    gutter = 8
    width = max(im.width for im in panels)
    height = sum(im.height for im in panels) + gutter * (len(panels) + 1)
    composite = Image.new("RGB", (width, height), (210, 210, 210))
    y = gutter
    for im in panels:
        composite.paste(im, (0, y))
        y += im.height + gutter

    out = OUT / "tablefinder-panels.png"
    composite.save(out, optimize=True)
    return out


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for path in (render_broken_encoding(), render_tablefinder_composite()):
        size = path.stat().st_size
        im = Image.open(path)
        print(f"{path.name}: {im.width}x{im.height}, {size // 1024} KB")


if __name__ == "__main__":
    main()
