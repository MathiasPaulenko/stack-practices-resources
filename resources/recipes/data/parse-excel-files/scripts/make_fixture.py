"""Generate the hostile fixture workbooks used by the whole lab.

Produces (into results/):
  fixture.xlsx       one workbook with every cell class that breaks parsers
  fixture-1904.xlsx  same date written in a 1904-epoch workbook
  big.xlsx           ~100k-row workbook for streaming benchmarks (skip with --small)

The formula-cache trick: openpyxl writes formulas with an empty <v></v>, so a
generated workbook has no cached results. To create a cell whose cache DOES
exist (what a file saved by Excel/LibreOffice looks like) we rewrite the sheet
XML inside the zip and inject the value — deterministic, no spreadsheet app
needed.
"""

import argparse
import datetime
import shutil
import zipfile
from pathlib import Path

from openpyxl import Workbook
from openpyxl.utils.datetime import MAC_EPOCH

RESULTS = Path(__file__).resolve().parent.parent / "results"

PROBES = [
    # (row, label, python value, number_format or None)
    (2, "plain_text", "hello", None),
    (3, "unicode", "café ☕ こんにちは", None),
    (4, "integer", 42, None),
    (5, "float", 3.14, None),
    (6, "date", datetime.datetime(2024, 3, 15), "yyyy-mm-dd"),
    (7, "datetime", datetime.datetime(2024, 3, 15, 14, 30, 0), "yyyy-mm-dd h:mm:ss"),
    (8, "leading_zero", "0042", None),
    (9, "bool_true", True, None),
    (10, "bool_false", False, None),
    (13, "empty_cell", None, None),  # never written: no cell element exists
    (14, "merged_value", "spanning", None),
    (15, "empty_string", "", None),
]


def build_fixture(path: Path) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "Probe"
    ws["A1"] = "probe"
    ws["B1"] = "value"
    for row, _label, value, fmt in PROBES:
        if row == 13:
            continue  # empty_cell: leave unwritten on purpose
        cell = ws.cell(row=row, column=2, value=value)
        if fmt:
            cell.number_format = fmt
        ws.cell(row=row, column=1, value=_label)
    ws["A13"] = "empty_cell"
    ws["B11"] = "=B4*2"  # cache injected below
    ws["A11"] = "formula_cached"
    ws["B12"] = "=B4+1"  # cache intentionally absent
    ws["A12"] = "formula_nocache"
    ws.merge_cells("B14:C14")  # C14 becomes the merged_absorbed probe target

    second = wb.create_sheet("Second")
    second["A1"] = "k"
    second["B1"] = "v"
    second["A2"] = "x"
    second["B2"] = 7

    wb.save(path)

    # Inject cached value 84 into B11's empty <v></v>.
    tmp = path.with_suffix(".tmp.xlsx")
    shutil.copy(path, tmp)
    with zipfile.ZipFile(tmp) as zin:
        entries = {n: zin.read(n) for n in zin.namelist()}
    sheet = entries["xl/worksheets/sheet1.xml"].decode("utf-8")
    needle = '<c r="B11"><f>B4*2</f><v></v></c>'
    assert needle in sheet, "openpyxl output shape changed; adjust injection"
    sheet = sheet.replace(needle, '<c r="B11"><f>B4*2</f><v>84</v></c>')
    entries["xl/worksheets/sheet1.xml"] = sheet.encode("utf-8")
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zout:
        for name, data in entries.items():
            zout.writestr(name, data)
    tmp.unlink()


def build_fixture_1904(path: Path) -> None:
    wb = Workbook()
    wb.epoch = MAC_EPOCH  # writes date1904="1" in workbook.xml
    ws = wb.active
    ws.title = "Probe"
    ws["A1"] = "probe"
    ws["B1"] = "value"
    ws["A2"] = "date1904_epoch"
    cell = ws["B2"]
    cell.value = datetime.datetime(2024, 3, 15)
    cell.number_format = "yyyy-mm-dd"
    ws["A3"] = "integer"
    ws["B3"] = 42
    wb.save(path)


def build_big(path: Path, rows: int = 100_000) -> None:
    wb = Workbook(write_only=True)
    ws = wb.create_sheet("Data")
    ws.append(["id", "name", "amount", "when", "active", "ratio", "note", "seq"])
    base = datetime.datetime(2024, 1, 1)
    for i in range(rows):
        ws.append([
            i,
            f"row-{i}",
            round(i * 1.37, 2),
            base + datetime.timedelta(days=i % 365),
            i % 2 == 0,
            i / 1000.0,
            "x" * (i % 40),
            i % 997,
        ])
    wb.save(path)
    # write_only stores strings as inlineStr, so no sharedStrings.xml is needed
    # by the spec — but openpyxl's own reader refuses files without the part.
    # Inject a properly registered empty one (content-type override + workbook
    # relationship) so strict OPC loaders like POI also accept the package.
    with zipfile.ZipFile(path) as zin:
        entries = {n: zin.read(n) for n in zin.namelist()}
    entries["xl/sharedStrings.xml"] = (
        b'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        b'<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" count="0" uniqueCount="0"/>'
    )
    ct = entries["[Content_Types].xml"].decode()
    override = ('<Override PartName="/xl/sharedStrings.xml" ContentType='
                '"application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"/>')
    entries["[Content_Types].xml"] = ct.replace("</Types>", override + "</Types>").encode()
    rels = entries["xl/_rels/workbook.xml.rels"].decode()
    rel = ('<Relationship Type="http://schemas.openxmlformats.org/officeDocument/2006/'
           'relationships/sharedStrings" Target="/xl/sharedStrings.xml" Id="rIdSharedStrings"/>')
    entries["xl/_rels/workbook.xml.rels"] = rels.replace("</Relationships>", rel + "</Relationships>").encode()
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zout:
        for name, data in entries.items():
            zout.writestr(name, data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--small", action="store_true", help="skip the 100k-row workbook")
    args = parser.parse_args()
    RESULTS.mkdir(exist_ok=True)
    build_fixture(RESULTS / "fixture.xlsx")
    build_fixture_1904(RESULTS / "fixture-1904.xlsx")
    print("fixture.xlsx + fixture-1904.xlsx written")
    if not args.small:
        build_big(RESULTS / "big.xlsx")
        print(f"big.xlsx written ({(RESULTS / 'big.xlsx').stat().st_size / 1e6:.1f} MB)")
