"""Extract a two-column paper by cropping each column region explicitly.

The inline fragment on the page is the with-block below, byte for byte.
Run from the companion root: python examples/crop_two_columns.py
"""

import pdfplumber  # pip install pdfplumber

with pdfplumber.open("corpus/two-column-paper.pdf") as pdf:
    page = pdf.pages[0]
    left = page.crop((0, 0, 290, page.height)).extract_text()
    right = page.crop((290, 0, page.width, page.height)).extract_text()

print("--- left column, first lines ---")
print("\n".join((left or "").splitlines()[:4]))
print("--- right column, first lines ---")
print("\n".join((right or "").splitlines()[:4]))
