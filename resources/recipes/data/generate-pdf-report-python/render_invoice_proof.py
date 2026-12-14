"""Render a side-by-side proof of the same batch invoice from both engines."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pymupdf
from PIL import Image, ImageChops, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
OUTPUT_DIR = ROOT / "output"
PROOF_DIR = OUTPUT_DIR / "invoice_proof"
FONT_PATH = ROOT / "assets" / "fonts" / "NotoSansSC-Bold.subset.ttf"
INVOICE_INDEX = 28
INVOICE_NAME = f"invoice_{INVOICE_INDEX:04d}_ORD-2626.pdf"
CLIP_PT = (0, 0, 595, 420)
ZOOM = 2


def generate_invoices() -> None:
    for engine in ("fpdf2", "reportlab"):
        target = PROOF_DIR / engine
        target.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [
                sys.executable,
                str(ROOT / "batch_invoices.py"),
                "--engine",
                engine,
                "--count",
                str(INVOICE_INDEX),
                "--output-dir",
                str(target),
            ],
            check=True,
            capture_output=True,
        )
        for pdf in target.glob("invoice_*.pdf"):
            if pdf.name != INVOICE_NAME:
                pdf.unlink()


def render_invoice(pdf_path: Path) -> Image.Image:
    doc = pymupdf.open(pdf_path)
    clip = pymupdf.Rect(*CLIP_PT)
    pixmap = doc[0].get_pixmap(matrix=pymupdf.Matrix(ZOOM, ZOOM), clip=clip, alpha=False)
    image = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
    return trim_margins(image)


def trim_margins(image: Image.Image, margin: int = 14) -> Image.Image:
    background = Image.new("RGB", image.size, "white")
    diff = ImageChops.difference(image, background).convert("L")
    bbox = diff.getbbox()
    if bbox is None:
        return image
    top = max(0, bbox[1] - margin)
    bottom = min(image.height, bbox[3] + margin)
    return image.crop((0, top, image.width, bottom))


def label_font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_PATH), size=size)


def panel(image: Image.Image, label: str) -> Image.Image:
    result = Image.new("RGB", (image.width, image.height + 40), "white")
    draw = ImageDraw.Draw(result)
    draw.text((6, 8), label, fill="#24292f", font=label_font(20))
    result.paste(image, (0, 40))
    draw.rectangle((0, 40, image.width - 1, result.height - 1), outline="#c8d0d8", width=1)
    return result


def compose() -> Image.Image:
    fpdf2_image = render_invoice(PROOF_DIR / "fpdf2" / INVOICE_NAME)
    reportlab_image = render_invoice(PROOF_DIR / "reportlab" / INVOICE_NAME)
    panels = [
        panel(fpdf2_image, "fpdf2 — same order, same data"),
        panel(reportlab_image, "ReportLab — same order, same data"),
    ]
    gap = 20
    width = max(p.width for p in panels)
    height = sum(p.height for p in panels) + gap
    result = Image.new("RGB", (width, height), "white")
    y = 0
    for p in panels:
        result.paste(p, (0, y))
        y += p.height + gap
    return result


def main() -> None:
    generate_invoices()
    composite = compose()
    out = OUTPUT_DIR / "invoice-proof.webp"
    composite.save(out, "WEBP", quality=82, method=6)
    print(f"Created {out} {composite.width}x{composite.height} {out.stat().st_size} bytes")


if __name__ == "__main__":
    main()
