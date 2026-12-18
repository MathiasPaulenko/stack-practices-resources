"""Validate a Polars DataFrame with the same contract.

The schema API mirrors the pandas one; the import changes to
``pandera.polars``. Requires: pip install "pandera[polars]"
"""

import polars as pl
import pandera.polars as pa_pl
from pandera.polars import Check, Column, DataFrameSchema

schema = DataFrameSchema(
    {
        "order_id": Column(int, checks=Check.gt(0), unique=True),
        "customer_id": Column(int),
        "amount": Column(float, checks=[Check.ge(0), Check.le(100_000)]),
        "status": Column(str, checks=Check.isin(["pending", "completed", "cancelled"])),
    },
    strict=True,
)

df = pl.DataFrame(
    {
        "order_id": [1001, 1002, 1003],
        "customer_id": [501, 502, 503],
        "amount": [249.90, 89.99, 1250.00],
        "status": ["completed", "pending", "completed"],
    }
)

if __name__ == "__main__":
    validated = schema.validate(df)
    print(f"polars validation passed: {validated.shape[0]} rows")
