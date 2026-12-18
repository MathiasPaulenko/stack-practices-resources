"""Validate a batch of orders against a schema, in one file.

The schema is the contract: types, ranges, enum values, uniqueness. Run it
against a DataFrame and invalid data raises before it reaches downstream
consumers. Requires: pip install "pandera[pandas]"
"""

import pandas as pd
import pandera.pandas as pa
from pandera.pandas import Check, Column, DataFrameSchema

schema = DataFrameSchema(
    {
        "order_id": Column(int, checks=Check.gt(0), unique=True),
        "customer_id": Column(int),
        "order_date": Column(pa.DateTime),
        "amount": Column(float, checks=[Check.ge(0), Check.le(100_000)]),
        "status": Column(str, checks=Check.isin(["pending", "completed", "cancelled"])),
        "quantity": Column(int, checks=Check.ge(1)),
    },
    strict=True,  # reject unexpected columns
    coerce=True,  # cast types before checking, e.g. CSV strings to numbers
)

df = pd.DataFrame(
    {
        "order_id": [1001, 1002, 1003],
        "customer_id": [501, 502, 503],
        "order_date": pd.to_datetime(["2026-01-05", "2026-01-05", "2026-01-06"]),
        "amount": [249.90, 89.99, 1250.00],
        "status": ["completed", "pending", "completed"],
        "quantity": [2, 1, 5],
    }
)

if __name__ == "__main__":
    validated = schema.validate(df)
    print(f"validation passed: {len(validated)} rows, {len(validated.columns)} columns")
