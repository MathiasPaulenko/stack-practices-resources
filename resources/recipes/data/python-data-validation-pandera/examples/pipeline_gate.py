"""Validate at pipeline boundaries: input on the way in, output on the way out.

The input schema protects the transformation from bad upstream data; the
output schema protects downstream consumers from bugs in the transformation
itself. Includes a quarantine splitter for batches with row-level failures.
"""

import pandas as pd
import pandera.pandas as pa
from pandera.pandas import Check, Column, DataFrameSchema

input_schema = DataFrameSchema(
    {
        "order_id": Column(int, checks=Check.gt(0), unique=True),
        "amount": Column(float, checks=Check.ge(0)),
    },
    strict=True,
    coerce=True,
)

output_schema = DataFrameSchema(
    {
        "order_id": Column(int, checks=Check.gt(0), unique=True),
        "amount": Column(float, checks=Check.ge(0)),
        "amount_with_tax": Column(float, checks=Check.ge(0)),
    },
    strict=True,
    coerce=True,
)


def process_orders(df: pd.DataFrame) -> pd.DataFrame:
    """Validate input, transform, validate output."""
    df = input_schema.validate(df)
    df["amount_with_tax"] = df["amount"] * 1.21
    return output_schema.validate(df)


def split_valid_invalid(df: pd.DataFrame, schema: DataFrameSchema):
    """Split a batch into valid rows and quarantined rows.

    Works for row-level violations (a bad value in one row). Schema-level
    drift — missing columns, extra columns, types that will not coerce —
    makes the whole batch unreadable: reject it instead of quarantining.
    """
    try:
        return schema.validate(df, lazy=True), df.iloc[0:0]
    except pa.errors.SchemaErrors as e:
        bad_index = e.failure_cases["index"].dropna().unique()
        quarantined = df.loc[bad_index]
        valid = df.drop(index=bad_index)
        return schema.validate(valid), quarantined


if __name__ == "__main__":
    batch = pd.DataFrame(
        {
            "order_id": [1001, 1002, 1003],
            "amount": [249.90, -50.00, 1250.00],
        }
    )
    valid, quarantined = split_valid_invalid(batch, input_schema)
    print(f"valid rows: {valid['order_id'].tolist()}")
    print(f"quarantined rows: {quarantined['order_id'].tolist()}")

    processed = process_orders(valid)
    print(f"pipeline output columns: {processed.columns.tolist()}")
