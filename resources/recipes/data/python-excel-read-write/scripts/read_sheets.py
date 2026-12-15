"""Read selections from the deterministic orders fixture."""

import pandas as pd

orders = pd.read_excel(
    "orders.xlsx",
    sheet_name="Orders",
    engine="openpyxl",
    dtype={"order_id": "string"},
)
selected = pd.read_excel(
    "orders.xlsx",
    sheet_name="Orders",
    usecols=["order_id", "quantity"],
    engine="openpyxl",
    dtype={"order_id": "string"},
)
all_sheets = pd.read_excel("orders.xlsx", sheet_name=None, engine="openpyxl")

first_id = orders.loc[0, "order_id"]
print(f"sheet names: {', '.join(all_sheets.keys())}")
print(f"Orders rows: {len(orders)}")
print(f"first order_id: {first_id} ({type(first_id).__name__})")
print(f"selected columns: {', '.join(selected.columns)}")
print("all sheets: " + ", ".join(f"{name}={len(frame)}" for name, frame in all_sheets.items()))
