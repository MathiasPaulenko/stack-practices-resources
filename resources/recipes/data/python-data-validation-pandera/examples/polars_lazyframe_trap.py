"""Demonstrate the LazyFrame validation trap, side by side.

The same schema, the same bad data (duplicate and negative order ids).
Eager validation raises; LazyFrame validation silently lets everything
through collect(). Requires: pip install "pandera[polars]"
"""

import polars as pl
import pandera.polars as pa_pl
from pandera.polars import Check, Column, DataFrameSchema

schema = DataFrameSchema(
    {"order_id": Column(int, checks=Check.gt(0), unique=True)},
    strict=True,
)

bad = pl.DataFrame({"order_id": [1, 1, -5]})

if __name__ == "__main__":
    try:
        schema.validate(bad)
        print("eager DataFrame: no error (unexpected)")
    except pa_pl.errors.SchemaError as e:
        print(f"eager DataFrame: SchemaError raised ({len(e.failure_cases)} failure case(s))")

    collected = schema.validate(bad.lazy()).collect()
    print(f"LazyFrame: no error, invalid data passed through collect: {collected['order_id'].to_list()}")
