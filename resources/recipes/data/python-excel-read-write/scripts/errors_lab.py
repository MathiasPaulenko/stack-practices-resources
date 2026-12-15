"""Reproduce common Excel errors and capture their real exception messages."""

import json
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook

VALID = Path("errors-valid.xlsx")


def capture(label: str, func) -> dict:
    try:
        func()
    except Exception as exc:
        return {"label": label, "type": type(exc).__name__, "message": str(exc).splitlines()[0]}
    return {"label": label, "type": "NO_ERROR", "message": "the operation unexpectedly succeeded"}


def main() -> None:
    frame = pd.DataFrame({"name": ["Alice"], "score": [85]})
    frame.to_excel(VALID, index=False, sheet_name="Sheet1", engine="openpyxl")

    old_xls = Path("legacy.xls")
    old_xls.write_bytes(b"not a real xls")
    corrupt = Path("corrupt.xlsx")
    corrupt.write_bytes(b"not a zip")

    def append_collision() -> None:
        with pd.ExcelWriter(VALID, mode="a", engine="openpyxl", if_sheet_exists="error") as writer:
            frame.to_excel(writer, sheet_name="Sheet1", index=False)

    cases = {
        "missing_optional_engine": capture(
            "read with xlrd when xlrd is not installed",
            lambda: pd.read_excel(VALID, engine="xlrd"),
        ),
        "xls_with_openpyxl": capture(
            "open a legacy .xls file with openpyxl",
            lambda: load_workbook(old_xls),
        ),
        "missing_sheet": capture(
            "read a sheet name that does not exist",
            lambda: pd.read_excel(VALID, sheet_name="Missing", engine="openpyxl"),
        ),
        "append_collision": capture(
            "append over an existing sheet with if_sheet_exists='error'",
            append_collision,
        ),
        "corrupt_xlsx": capture(
            "open a corrupt .xlsx zip container",
            lambda: load_workbook(corrupt),
        ),
        "unknown_engine": capture(
            "request an engine that pandas does not know",
            lambda: pd.read_excel(VALID, engine="notreal"),
        ),
    }

    Path("errors.json").write_text(json.dumps(cases, indent=2), encoding="utf-8")
    lines = ["case,exception,message"]
    for name, case in cases.items():
        lines.append(f"{name},{case['type']},{case['message']}")
    transcript = "\n".join(lines) + "\n"
    Path("errors-transcript.txt").write_text(transcript, encoding="utf-8")
    print(transcript, end="")


if __name__ == "__main__":
    main()
