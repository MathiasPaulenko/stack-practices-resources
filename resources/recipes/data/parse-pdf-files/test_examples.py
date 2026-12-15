"""Executable verification for the versioned examples.

Two layers of drift detection:

1. Every example in examples/ runs against the real corpus and produces the
   output the page implies. If a library changes its API or a fixture breaks,
   this fails.
2. The inline code blocks of the recipe page (EN and ES) are compared byte for
   byte against the example files. The only normalization is line endings
   (CRLF -> LF on both sides), because those are a git checkout artifact on
   Windows, not content. Everything else — indentation, comments, blank
   lines, spacing — must match exactly. Full snippets must equal their file;
   fragments the page presents as partial extracts must appear verbatim
   inside their file. If the web repo is not checked out next to this one,
   the byte check is skipped with a warning.

Run from this directory: python test_examples.py
"""

import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).parent
EXAMPLES = HERE / "examples"
WEB_REPO = HERE.parents[3].parent / "stack-practices-web"
PAGE = WEB_REPO / "src" / "content" / "recipes" / "data"

FAILURES = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(("PASS " if ok else "FAIL ") + name + (f" — {detail}" if detail and not ok else ""))
    if not ok:
        FAILURES.append(name)


def run_example(script: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(EXAMPLES / script)],
        cwd=HERE, capture_output=True, text=True, timeout=120,
    )


def test_tables_loop() -> None:
    r = run_example("extract_tables_loop.py")
    check("extract_tables_loop runs", r.returncode == 0, r.stderr.strip()[:200])
    out = r.stdout
    for marker in (
        "['Item', 'Description', 'Qty', 'Unit price', 'Amount']",
        "['HP-1042', 'Stainless hex bolts M8 x 40 (box of 100)', '12', '18.40', '220.80']",
        "['HP-2210', 'Nitrile gasket sheet 300 x 300 mm', '4', '9.75', '39.00']",
        "['HP-3307', 'Copper sealing washer M8 (pack of 50)', '6', '3.20', '19.20']",
    ):
        check(f"tables output has {marker[:30]}…", marker in out, out[:200])


def test_crop_two_columns() -> None:
    r = run_example("crop_two_columns.py")
    check("crop_two_columns runs", r.returncode == 0, r.stderr.strip()[:200])
    out = r.stdout
    left_start = "Extraction pipelines fail in ways that are hard to predict"
    right_start = "the reading order survived"
    check("left column recovered", left_start in out)
    check("right column recovered", right_start in out)
    left_section = out.split("--- right column")[0]
    check("no interleaving in crop output", right_start not in left_section)


def test_unlock_pikepdf() -> None:
    target = HERE / "unlocked.pdf"
    target.unlink(missing_ok=True)
    r = run_example("unlock_pikepdf.py")
    check("unlock_pikepdf runs", r.returncode == 0, r.stderr.strip()[:200])
    check("unlocked.pdf written", target.exists())
    if target.exists():
        import pymupdf

        doc = pymupdf.open(target)
        text = "".join(p.get_text() for p in doc)
        doc.close()
        check("unlocked opens without password", "12,480.55" in text)
        target.unlink()


def lf(data: bytes) -> bytes:
    return data.replace(b"\r\n", b"\n")


def python_blocks(page_bytes: bytes) -> list[bytes]:
    text = lf(page_bytes).decode("utf8")
    return [m.encode("utf8") for m in re.findall(r"```python\n(.*?)```", text, re.S)]


def byte_verbatim(lang_file: str) -> None:
    page_path = PAGE / lang_file
    if not page_path.exists():
        print(f"SKIP byte-verbatim for {lang_file} — web repo not found at {WEB_REPO}")
        return
    blocks = python_blocks(page_path.read_bytes())

    for name in ("extract_tables_loop.py", "unlock_pikepdf.py"):
        file_bytes = lf((EXAMPLES / name).read_bytes())
        hit = any(file_bytes == block for block in blocks)
        check(f"{name} byte-verbatim in {lang_file}", hit)

    crop_file = lf((EXAMPLES / "crop_two_columns.py").read_bytes())
    fragment = (
        b'with pdfplumber.open("corpus/two-column-paper.pdf") as pdf:\n'
        b"    page = pdf.pages[0]\n"
        b"    left = page.crop((0, 0, 290, page.height)).extract_text()\n"
        b"    right = page.crop((290, 0, page.width, page.height)).extract_text()\n"
    )
    check("crop fragment verbatim inside example file", fragment in crop_file)
    hit = any(fragment == block for block in blocks)
    check(f"crop fragment byte-verbatim in {lang_file}", hit)


def main() -> None:
    test_tables_loop()
    test_crop_two_columns()
    test_unlock_pikepdf()
    byte_verbatim("parse-pdf-files.md")
    byte_verbatim("parse-pdf-files.es.md")

    print()
    if FAILURES:
        print(f"{len(FAILURES)} check(s) FAILED")
        sys.exit(1)
    print("all example checks passed")


if __name__ == "__main__":
    main()
