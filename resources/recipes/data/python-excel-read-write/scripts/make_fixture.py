"""Create the small workbook fixture and the benchmark input workbook."""

import argparse
from datetime import datetime
from pathlib import Path

import xlsxwriter
from openpyxl import Workbook

COLUMNS = ["id", "customer", "date", "quantity", "unit_price", "active", "notes", "empty"]


def make_orders(path: Path) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "Orders"
    ws.append(["order_id", "customer", "order_date", "quantity", "unit_price", "active", "notes"])
    rows = [
        ("00123", "José — Café", datetime(2026, 1, 15, 10, 30), 2, 19.5, True, "first order"),
        ("00124", "Alice", datetime(2026, 1, 16, 9, 0), 1, 42.0, True, None),
        ("00125", "Bob", datetime(2026, 1, 17, 14, 45), 5, 8.75, False, "hold"),
        ("00126", "Marta", datetime(2026, 1, 18, 8, 15), 3, 12.3, True, "unicode — test"),
    ]
    for row in rows:
        ws.append(row)
    for cell in ws["C"][1:]:
        cell.number_format = "yyyy-mm-dd hh:mm"

    returns = wb.create_sheet("Returns")
    returns.append(["order_id", "reason"])
    returns.append(("00125", "damaged"))
    wb.save(path)
    wb.close()


def generated_rows(count: int):
    for index in range(count):
        yield (
            index,
            f"customer-{index % 1000}",
            f"2026-01-{index % 28 + 1:02d}",
            index % 7,
            round((index % 97) * 1.25, 2),
            bool(index % 2),
            "notes padding for width" if index % 3 == 0 else "notes",
            None,
        )


def make_benchmark_input(path: Path, count: int) -> None:
    workbook = xlsxwriter.Workbook(path, {"constant_memory": True})
    worksheet = workbook.add_worksheet("Data")
    worksheet.write_row(0, 0, COLUMNS)
    for row_index, row in enumerate(generated_rows(count), start=1):
        worksheet.write_row(row_index, 0, row)
    workbook.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bench-rows", type=int, default=100_000)
    args = parser.parse_args()

    make_orders(Path("orders.xlsx"))
    make_benchmark_input(Path("bench-input.xlsx"), args.bench_rows)
    print("wrote orders.xlsx (4 rows, 2 sheets)")
    print(f"wrote bench-input.xlsx ({args.bench_rows} rows, {len(COLUMNS)} columns)")


if __name__ == "__main__":
    main()
