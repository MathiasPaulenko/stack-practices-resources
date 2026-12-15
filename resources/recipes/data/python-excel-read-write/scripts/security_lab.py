"""Small defensive experiments for formula injection and zip inspection."""

import json
import re
import zipfile
from pathlib import Path

import pandas as pd
import xlsxwriter
from openpyxl import Workbook

PAYLOAD = "=1+1"


def inspect_cell(path: Path) -> dict:
    with zipfile.ZipFile(path) as archive:
        xml = archive.read("xl/worksheets/sheet1.xml").decode("utf-8")
    match = re.search(r'<c r="A1".*?</c>', xml)
    cell_xml = match.group(0) if match else ""
    return {
        "cell_xml": cell_xml,
        "stored_as": "formula" if "<f>" in cell_xml else "string",
    }


def write_openpyxl_naive(path: Path) -> None:
    wb = Workbook()
    wb.active["A1"] = PAYLOAD
    wb.save(path)
    wb.close()


def write_openpyxl_forced_string(path: Path) -> None:
    wb = Workbook()
    cell = wb.active.cell(row=1, column=1, value=PAYLOAD)
    cell.data_type = "s"
    wb.save(path)
    wb.close()


def write_xlsxwriter(path: Path, safe: bool, explicit_string: bool = False) -> None:
    options = {"strings_to_formulas": False} if safe else {}
    workbook = xlsxwriter.Workbook(path, options)
    worksheet = workbook.add_worksheet()
    if explicit_string:
        worksheet.write_string(0, 0, PAYLOAD)
    else:
        worksheet.write(0, 0, PAYLOAD)
    workbook.close()


def inspect_zip_limits(path: Path, max_uncompressed_bytes: int = 50_000_000, max_ratio: float = 500.0) -> dict:
    with zipfile.ZipFile(path) as archive:
        entries = archive.infolist()
        compressed = sum(entry.compress_size for entry in entries)
        uncompressed = sum(entry.file_size for entry in entries)
    ratio = uncompressed / max(compressed, 1)
    return {
        "entries_checked": len(entries),
        "compressed_bytes": compressed,
        "uncompressed_bytes": uncompressed,
        "compression_ratio": round(ratio, 2),
        "max_uncompressed_bytes": max_uncompressed_bytes,
        "max_ratio": max_ratio,
        "rejected": uncompressed > max_uncompressed_bytes or ratio > max_ratio,
    }


def main() -> None:
    paths = {
        "openpyxl_naive": Path("security-openpyxl-naive.xlsx"),
        "openpyxl_forced_string": Path("security-openpyxl-forced-string.xlsx"),
        "xlsxwriter_default_write": Path("security-xlsxwriter-default.xlsx"),
        "xlsxwriter_safe_option": Path("security-xlsxwriter-safe.xlsx"),
        "xlsxwriter_write_string": Path("security-xlsxwriter-write-string.xlsx"),
    }
    write_openpyxl_naive(paths["openpyxl_naive"])
    write_openpyxl_forced_string(paths["openpyxl_forced_string"])
    write_xlsxwriter(paths["xlsxwriter_default_write"], safe=False)
    write_xlsxwriter(paths["xlsxwriter_safe_option"], safe=True)
    write_xlsxwriter(paths["xlsxwriter_write_string"], safe=False, explicit_string=True)

    data = {name: inspect_cell(path) for name, path in paths.items()}

    normal = Path("security-normal.xlsx")
    pd.DataFrame({"name": ["Alice", "Bob"], "score": [85, 92]}).to_excel(
        normal, index=False, engine="openpyxl"
    )
    data["zip_guard"] = inspect_zip_limits(normal)
    data["mitigation_note"] = (
        "A string cell cannot execute as a formula. Prefer rejecting formula-like user input or forcing "
        "string storage; do not rely on quote characters as a universal escape."
    )

    Path("security-lab.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    lines = ["case,stored_as"]
    for name in paths:
        lines.append(f"{name},{data[name]['stored_as']}")
    guard = data["zip_guard"]
    lines.append(
        "zip_guard,{entries} entries, {compressed} compressed bytes, "
        "{uncompressed} uncompressed bytes, ratio {ratio}, rejected={rejected}".format(
            entries=guard["entries_checked"],
            compressed=guard["compressed_bytes"],
            uncompressed=guard["uncompressed_bytes"],
            ratio=guard["compression_ratio"],
            rejected=guard["rejected"],
        )
    )
    transcript = "\n".join(lines) + "\n"
    Path("security-lab-transcript.txt").write_text(transcript, encoding="utf-8")
    print(transcript, end="")


if __name__ == "__main__":
    main()
