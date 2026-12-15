"""Reproduce the formula-cache behavior of openpyxl and pandas."""

import json
import re
import zipfile
from pathlib import Path

import pandas as pd
from openpyxl import Workbook, load_workbook

NO_CACHE = Path("formulas-no-cache.xlsx")
WITH_CACHE = Path("formulas-with-cache.xlsx")


def write_formula_workbook(path: Path) -> None:
    wb = Workbook()
    ws = wb.active
    ws["A1"] = 10
    ws["A2"] = 20
    ws["A3"] = 30
    ws["A4"] = "=SUM(A1:A3)"
    ws["A5"] = "=AVERAGE(A1:A3)"
    wb.save(path)
    wb.close()


def inject_cached_values(source: Path, target: Path) -> None:
    with zipfile.ZipFile(source) as zin, zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "xl/worksheets/sheet1.xml":
                xml = data.decode("utf-8")
                xml = xml.replace("<f>SUM(A1:A3)</f><v />", "<f>SUM(A1:A3)</f><v>60</v>")
                xml = xml.replace("<f>AVERAGE(A1:A3)</f><v />", "<f>AVERAGE(A1:A3)</f><v>20</v>")
                data = xml.encode("utf-8")
            zout.writestr(item, data)


def cell_xml(path: Path, coordinate: str) -> str:
    with zipfile.ZipFile(path) as archive:
        xml = archive.read("xl/worksheets/sheet1.xml").decode("utf-8")
    match = re.search(rf'<c r="{coordinate}".*?</c>', xml)
    return match.group(0) if match else ""


def inspect(path: Path) -> dict:
    formula_wb = load_workbook(path, data_only=False)
    values_wb = load_workbook(path, data_only=True)
    formula_ws = formula_wb.active
    values_ws = values_wb.active
    frame = pd.read_excel(path, header=None, engine="openpyxl")
    xml = cell_xml(path, "A4")
    value_match = re.search(r"<v(?:\s*/|>(.*?)</v>)", xml)

    result = {
        "openpyxl_formula_view": {"A4": formula_ws["A4"].value, "A5": formula_ws["A5"].value},
        "openpyxl_data_only": {"A4": values_ws["A4"].value, "A5": values_ws["A5"].value},
        "pandas_shape": list(frame.shape),
        "pandas_column_0": [None if pd.isna(value) else value for value in frame[0].tolist()],
        "sheet_xml": {
            "A4_has_formula": "<f>" in xml,
            "A4_has_cached_value": bool(value_match and value_match.group(1)),
            "A4_cached_value": value_match.group(1) if value_match else None,
        },
    }
    formula_wb.close()
    values_wb.close()
    return result


def main() -> None:
    write_formula_workbook(NO_CACHE)
    inject_cached_values(NO_CACHE, WITH_CACHE)
    data = {
        "no_cache": inspect(NO_CACHE),
        "with_cache": inspect(WITH_CACHE),
        "cache_injection_note": (
            "The cached values in formulas-with-cache.xlsx were inserted into sheet XML "
            "to reproduce what a spreadsheet application writes after recalculation."
        ),
    }
    Path("formula-cache.json").write_text(json.dumps(data, indent=2), encoding="utf-8")

    lines = [
        "openpyxl wrote formulas-no-cache.xlsx (formula strings only)",
        f"data_only=False: A4={data['no_cache']['openpyxl_formula_view']['A4']!r}, A5={data['no_cache']['openpyxl_formula_view']['A5']!r}",
        f"data_only=True without cache: A4={data['no_cache']['openpyxl_data_only']['A4']!r}, A5={data['no_cache']['openpyxl_data_only']['A5']!r}",
        f"pandas/openpyxl shape without cache: {tuple(data['no_cache']['pandas_shape'])}",
        "injected cached values into formulas-with-cache.xlsx at XML level",
        f"data_only=True with cache: A4={data['with_cache']['openpyxl_data_only']['A4']!r}, A5={data['with_cache']['openpyxl_data_only']['A5']!r}",
        f"pandas/openpyxl shape with cache: {tuple(data['with_cache']['pandas_shape'])}",
    ]
    transcript = "\n".join(lines) + "\n"
    Path("formula-cache-transcript.txt").write_text(transcript, encoding="utf-8")
    print(transcript, end="")


if __name__ == "__main__":
    main()
