"""Render lab workbooks to PNG through real Excel, for visual evidence.

Evidence-generation script: requires Windows with Microsoft Excel installed.
Excel opens each workbook read-only, prints each sheet to PDF, then PyMuPDF
rasterizes the pages and PIL trims the paper margins. Nothing is simulated:
the pixels are whatever Excel's own print engine produced.

The output bytes depend on the machine: the Office UI language decides whether
booleans print as TRUE/FALSE or VERDADERO/FALSO, the regional settings decide
decimal separators, and the Excel build can shift font rendering. The manifest
records the canonical environment the versioned renders were produced with;
re-running elsewhere warns when the current environment diverges from it.
"""

import ctypes
import hashlib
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
MANIFEST_PATH = RENDER_DIR / "render-manifest.json"

WORKBOOKS = [
    "quickstart-report.xlsx",
    "sales-report.xlsx",
    "append-base.xlsx",
    "append-openpyxl.xlsx",
    "append-pandas.xlsx",
]

XL_TYPE_PDF = 0
XL_QUALITY_STANDARD = 0
MSO_LANGUAGE_ID_UI = 2
XL_DECIMAL_SEPARATOR = 3
XL_THOUSANDS_SEPARATOR = 4
XL_LIST_SEPARATOR = 5
DPI_SCALE = 3
TRIM_PADDING_PX = 24

GUARDRAIL_KEYS = ["windows_user_locale", "excel_ui_language_lcid", "excel_version"]


def probe_environment(excel) -> dict:
    environment = {"excel_version": excel.Version}
    try:
        buffer = ctypes.create_unicode_buffer(85)
        ctypes.windll.kernel32.GetUserDefaultLocaleName(buffer, 85)
        environment["windows_user_locale"] = buffer.value
    except Exception:
        environment["windows_user_locale"] = None
    try:
        buffer = ctypes.create_unicode_buffer(85)
        ctypes.windll.kernel32.GetSystemDefaultLocaleName(buffer, 85)
        environment["windows_system_locale"] = buffer.value
    except Exception:
        environment["windows_system_locale"] = None
    try:
        environment["excel_ui_language_lcid"] = excel.LanguageSettings.LanguageID(
            MSO_LANGUAGE_ID_UI
        )
    except Exception:
        environment["excel_ui_language_lcid"] = None
    for key, index in [
        ("decimal_separator", XL_DECIMAL_SEPARATOR),
        ("thousands_separator", XL_THOUSANDS_SEPARATOR),
        ("list_separator", XL_LIST_SEPARATOR),
    ]:
        try:
            environment[key] = excel.International[index - 1]
        except Exception:
            environment[key] = None
    return environment


def load_canonical_environment() -> dict | None:
    if not MANIFEST_PATH.exists():
        return None
    try:
        existing = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None
    return existing.get("environment")


def warn_if_environment_diverges(canonical: dict, current: dict) -> None:
    for key in GUARDRAIL_KEYS:
        before = canonical.get(key)
        now = current.get(key)
        if before != now:
            print(
                f"warning: {key} is {now!r} but the canonical renders were made "
                f"with {before!r}; regenerated PNG bytes will differ from the "
                f"versioned ones. Do not commit them unless the canonical "
                f"render environment is being migrated deliberately.",
                file=sys.stderr,
            )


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


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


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
                "sha256": sha256_file(png_path),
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


def drop_stale_pages(manifest: dict) -> None:
    produced = {
        page["file"]
        for workbook in manifest["workbooks"].values()
        for page in workbook["pages"]
    }
    for stale in sorted(RENDER_DIR.glob("*-p*.png")):
        if stale.name not in produced:
            print(f"removed stale render {stale.name}: no longer produced by the pipeline")
            stale.unlink()


def main() -> None:
    RENDER_DIR.mkdir(parents=True, exist_ok=True)
    PDF_DIR.mkdir(parents=True, exist_ok=True)

    canonical = load_canonical_environment()

    pythoncom.CoInitialize()
    excel = win32com.client.DispatchEx("Excel.Application")
    excel.Visible = False
    excel.DisplayAlerts = False

    current_environment = probe_environment(excel)
    if canonical is None:
        canonical = current_environment
    else:
        warn_if_environment_diverges(canonical, current_environment)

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

    drop_stale_pages(manifest)

    manifest["environment"] = canonical
    manifest["rendered_with"] = current_environment
    manifest["rendered_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"wrote {MANIFEST_PATH}")


if __name__ == "__main__":
    main()
