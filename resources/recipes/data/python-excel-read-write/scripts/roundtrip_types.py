"""Record how common cell types survive an Excel round trip."""

import json
from datetime import datetime
from pathlib import Path

import pandas as pd
from openpyxl import Workbook, load_workbook

FIXTURE = Path("type-roundtrip.xlsx")

ROWS = [
    ("leading zeros", "00123"),
    ("unicode", "José — Café"),
    ("date", datetime(2026, 1, 15, 10, 30)),
    ("boolean true", True),
    ("boolean false", False),
    ("integer", 42),
    ("float", 2.5),
    ("empty", None),
    ("ratio", 0.15),
]


def create_fixture(path: Path) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "Types"
    ws.append(["case", "value"])
    for row in ROWS:
        ws.append(row)
    ws["B4"].number_format = "yyyy-mm-dd hh:mm"
    ws["B10"].number_format = "0.0%"
    wb.save(path)
    wb.close()


def scalar_type(value) -> str:
    if isinstance(value, (datetime, pd.Timestamp)):
        return "datetime"
    if value is None:
        return "NoneType"
    return type(value).__name__


def scalar_json(value):
    if isinstance(value, (datetime, pd.Timestamp)):
        return value.isoformat()
    if pd.isna(value):
        return None
    return value


def pandas_row(frame: pd.DataFrame, case: str) -> dict:
    value = frame.loc[frame["case"] == case, "value"].iloc[0]
    return {
        "value": scalar_json(value),
        "type": scalar_type(value),
        "is_nan": bool(pd.isna(value)),
    }


def main() -> None:
    create_fixture(FIXTURE)
    wb = load_workbook(FIXTURE, data_only=True)
    ws = wb["Types"]
    openpyxl_rows = {
        row[0]: {"value": scalar_json(row[1]), "type": scalar_type(row[1])}
        for row in ws.iter_rows(min_row=2, values_only=True)
    }
    wb.close()

    frames = {
        "pandas_openpyxl": pd.read_excel(FIXTURE, sheet_name="Types", engine="openpyxl"),
        "pandas_calamine": pd.read_excel(FIXTURE, sheet_name="Types", engine="calamine"),
    }

    data = {}
    for case, _ in ROWS:
        data[case] = {"openpyxl": openpyxl_rows[case]}
        for label, frame in frames.items():
            data[case][label] = pandas_row(frame, case)

    Path("type-roundtrip.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    def display(row: dict) -> str:
        return "NaN" if row.get("is_nan") else repr(row["value"])

    lines = ["case,openpyxl,pandas/openpyxl,pandas/calamine"]
    for case, row in data.items():
        lines.append(
            "{case},{ov} ({ot}),{pv} ({pt}),{cv} ({ct})".format(
                case=case,
                ov=display(row["openpyxl"]),
                ot=row["openpyxl"]["type"],
                pv=display(row["pandas_openpyxl"]),
                pt=row["pandas_openpyxl"]["type"],
                cv=display(row["pandas_calamine"]),
                ct=row["pandas_calamine"]["type"],
            )
        )
    transcript = "\n".join(lines) + "\n"
    Path("type-roundtrip-transcript.txt").write_text(transcript, encoding="utf-8")
    print(transcript, end="")


if __name__ == "__main__":
    main()
