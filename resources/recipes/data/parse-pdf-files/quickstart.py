"""Copy-paste starter: extract text from a PDF in Python.

pymupdf is the resilient default: in the corpus benchmark it was the only
Python library that still read the malformed-truncated fixture, and it is
the fastest of the three on every file. Switch to pdfplumber when tables
are the point (see extract_tables below) and to pypdf when you need to
write PDFs, not just read them.
"""

import sys

import pymupdf  # pip install pymupdf


def extract_text(path: str, password: str | None = None) -> str:
    doc = pymupdf.open(path)
    if doc.needs_pass:
        if not password or not doc.authenticate(password):
            doc.close()
            raise ValueError("PDF is encrypted and the password did not work")
    text = "\n".join(page.get_text() for page in doc)
    doc.close()
    if not text.strip():
        raise ValueError(
            "No text layer found - the PDF is probably a scan; run OCR first"
        )
    return text


def extract_tables(path: str) -> list[list[list[str | None]]]:
    import pdfplumber  # pip install pdfplumber

    tables = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            tables.extend(page.extract_tables())
    return tables


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else "corpus/simple-text.pdf"
    print(extract_text(target))
