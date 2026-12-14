"""Generate the deterministic orders fixture used by the report harness."""

from __future__ import annotations

import csv
import random
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

OUTPUT = Path(__file__).with_name("orders_report_fixture.csv")

CUSTOMERS = [
    "José Alvarez",
    "Müller GmbH",
    "Lukasz Kowalski",
    "Renée O'Connor",
    "Aster Analytics",
    "Nordwind Traders",
    "Crème brûlée Bakery",
    "São Paulo Components",
    "\u5317\u4eac\u7cbe\u5bc6\u673a\u68b0\u6709\u9650\u516c\u53f8",
]

PRODUCTS = [
    "Industrial sensor calibration service — extended warranty",
    "Replacement valve assembly",
    "Emergency replacement pump — high viscosity, food grade, extended service contract",
    "Quarterly preventive maintenance",
    "Stainless steel coupling kit",
    "Control board firmware update and on-site validation",
    "Premium support retainer — multi-line item with verbose customer-facing description",
    "Filter cartridge pack",
    "\u9ad8\u7cbe\u5ea6\u8f93\u9001\u5e26 — \u8010\u70ed\u578b",
]

REGIONS = ["North", "South", "East", "West"]


def money(value: Decimal) -> str:
    return str(value.quantize(Decimal("0.01")))


def build_rows() -> list[dict[str, str]]:
    rng = random.Random(20260701)
    rows: list[dict[str, str]] = []
    start = date(2026, 7, 1)

    for index in range(72):
        order_date = start + timedelta(days=index % 89)
        customer = CUSTOMERS[index % len(CUSTOMERS)]
        product = PRODUCTS[(index * 3 + index // 5) % len(PRODUCTS)]
        quantity = (index % 5) + 1
        unit_price = Decimal("74.25") + Decimal((index * 37) % 420) + Decimal("0.37")

        if index == 17:
            quantity = -1
            product = "Returned replacement valve assembly"
        elif index == 41:
            quantity = 0
            product = "Cancelled inspection visit — no charge"

        rows.append(
            {
                "order_id": f"ORD-{2600 + index}",
                "order_date": order_date.isoformat(),
                "customer": customer,
                "region": REGIONS[index % len(REGIONS)],
                "product": product,
                "quantity": str(quantity),
                "unit_price": money(unit_price),
            }
        )

    rows.insert(
        3,
        {
            "order_id": "ORD-2600A",
            "order_date": "2026-07-04",
            "customer": "Müller GmbH",
            "region": "East",
            "product": "Custom actuator housing — non-standard length, customer-approved engineering note with wrapping behavior",
            "quantity": "2",
            "unit_price": "612.80",
        },
    )
    return rows


def main() -> None:
    rows = build_rows()
    with OUTPUT.open("w", newline="", encoding="utf-8") as csvfile:
        writer = csv.DictWriter(
            csvfile,
            fieldnames=[
                "order_id",
                "order_date",
                "customer",
                "region",
                "product",
                "quantity",
                "unit_price",
            ],
        )
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} rows to {OUTPUT.name}")


if __name__ == "__main__":
    main()
