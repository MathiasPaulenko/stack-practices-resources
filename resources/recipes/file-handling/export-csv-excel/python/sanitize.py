"""CSV injection sanitization, following the current OWASP guidance.

Two export modes, because there is no single transformation that is safe
for every consumer:

- mode="machine"      writes the data exactly as stored. Correct when the
                      file feeds another program. Any prefix added here is
                      data corruption from the consumer's point of view.
- mode="spreadsheet"  rewrites dangerous cells so Excel/LibreOffice do not
                      execute them as formulas. Correct when a human opens
                      the file in a spreadsheet application.

The dangerous-start set comes from OWASP's CSV Injection page and is wider
than the =, +, -, @ most posts mention: it includes tab, CR, LF and the
full-width variants seen in some locales.

Why not the classic "prepend a single quote" trick: OWASP warns that Excel
can strip quotes or escapes when a CSV is saved and re-opened, reviving the
formula. The Excel-resistant form documented there is a tab character
inside the quoted field. The tab survives in the data — which is exactly
why machine consumers must get the raw file instead.
"""

DANGEROUS_PREFIXES = (
    "=", "+", "-", "@",
    "\t", "\r", "\n",
    "＝", "＋", "－", "＠",  # full-width variants (e.g. Japanese locales)
)


def is_dangerous(value: object) -> bool:
    return isinstance(value, str) and len(value) > 0 and value.startswith(DANGEROUS_PREFIXES)


def sanitize_cell(value: object, mode: str = "spreadsheet") -> object:
    """Return the cell ready for writing in the given export mode."""
    if mode == "machine":
        return value
    if mode != "spreadsheet":
        raise ValueError(f"unknown mode {mode!r}")
    if is_dangerous(value):
        # tab inside the quoted field: the cell is forced to text in Excel
        # and, unlike the quote prefix, the protection survives save/re-open.
        # The writer must quote the field for this to hold — csv.writer does
        # because the tab is inside the value.
        return "\t" + str(value)
    return value


def sanitize_row(row, mode: str = "spreadsheet"):
    return [sanitize_cell(value, mode) for value in row]
