"""Generate the order fixtures used across the examples.

Two small CSVs, deterministic and versioned:

- ``orders_valid.csv``: a clean batch that passes the schema.
- ``orders_drifted.csv``: the same batch after a simulated upstream drift:
  one amount arrives as a currency string, one status leaves the enum,
  one customer_id goes missing, a duplicate order_id appears, and an
  unexpected ``internal_notes`` column shows up.
"""

from pathlib import Path

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"

HEADER = "order_id,customer_id,order_date,amount,status,quantity"

VALID_ROWS = [
    "1001,501,2026-01-05,249.90,completed,2",
    "1002,502,2026-01-05,89.99,pending,1",
    "1003,503,2026-01-06,1250.00,completed,5",
    "1004,504,2026-01-06,34.50,cancelled,1",
    "1005,505,2026-01-07,540.75,completed,3",
    "1006,506,2026-01-07,99.00,pending,1",
    "1007,507,2026-01-08,760.20,completed,4",
    "1008,508,2026-01-08,15.99,pending,1",
]

# Same batch, but upstream drifted. Failures are deliberate:
# - 1003: amount arrives as "$1,250.00" instead of a clean number
# - 1004: status "refunded" is not in the enum
# - 1006: customer_id is empty
# - 1008: order_id duplicates 1007
# - every row: unexpected internal_notes column appended by upstream
DRIFTED_ROWS = [
    "1001,501,2026-01-05,249.90,completed,2,fragile",
    "1002,502,2026-01-05,89.99,pending,1,",
    '1003,503,2026-01-06,"$1,250.00",completed,5,vip',
    "1004,504,2026-01-06,34.50,refunded,1,",
    "1005,505,2026-01-07,540.75,completed,3,",
    "1006,,2026-01-07,99.00,pending,1,gift",
    "1007,507,2026-01-08,760.20,completed,4,",
    "1007,508,2026-01-08,15.99,pending,1,",
]


def main() -> None:
    FIXTURES.mkdir(exist_ok=True)
    (FIXTURES / "orders_valid.csv").write_text(
        HEADER + "\n" + "\n".join(VALID_ROWS) + "\n", encoding="utf-8"
    )
    (FIXTURES / "orders_drifted.csv").write_text(
        HEADER + ",internal_notes\n" + "\n".join(DRIFTED_ROWS) + "\n", encoding="utf-8"
    )
    print(f"wrote {len(VALID_ROWS)} valid rows and {len(DRIFTED_ROWS)} drifted rows")


if __name__ == "__main__":
    main()
