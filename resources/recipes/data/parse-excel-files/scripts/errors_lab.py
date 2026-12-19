"""Reproduce the real exceptions and warnings of the Python Excel ecosystem.

Each case prints its label, the exact exception type and message, or the
warning text — captured into results/errors-python.txt by run_extract_all.
"""

import sys
import warnings
from pathlib import Path

RESULTS = Path(__file__).resolve().parent.parent / "results"


def show(label, fn):
    print(f"--- {label}")
    try:
        result = fn()
        print(f"no error: {result}")
    except Exception as exc:  # noqa: BLE001 — the point is catching everything
        print(f"{type(exc).__module__}.{type(exc).__name__}: {exc}")


def main():
    corrupt = RESULTS / "corrupt.xlsx"
    corrupt.write_text("this is not a zip file, it is a renamed text export")

    import pandas as pd
    from openpyxl import load_workbook

    print("=== python", sys.version.split()[0], "| pandas", pd.__version__)
    import openpyxl
    print("=== openpyxl", openpyxl.__version__)

    # pandas 3.1 default-engine deprecation: only fires when calamine is
    # installed and the caller does not pass engine= explicitly.
    print("--- pandas read_excel without engine (calamine installed)")
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        pd.read_excel(RESULTS / "fixture.xlsx", sheet_name="Probe")
        if caught:
            for w in caught:
                print(f"{w.category.__name__}: {str(w.message).splitlines()[0]}")
        else:
            print("no warning emitted")

    show("openpyxl wrong sheet name", lambda: load_workbook(RESULTS / "fixture.xlsx")["Data"])
    show("openpyxl missing file", lambda: load_workbook(RESULTS / "nope.xlsx"))
    show("openpyxl corrupt/renamed file", lambda: load_workbook(corrupt))

    def xlrd_on_xlsx():
        import xlrd
        return xlrd.open_workbook(RESULTS / "fixture.xlsx")

    show(f"xlrd {__import__('xlrd').__version__} opening .xlsx", xlrd_on_xlsx)

    def pandas_xlrd_engine():
        return pd.read_excel(RESULTS / "fixture.xlsx", engine="xlrd")

    show("pandas engine='xlrd' on .xlsx", pandas_xlrd_engine)


if __name__ == "__main__":
    main()
