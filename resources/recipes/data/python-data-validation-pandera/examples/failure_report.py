"""Read the failure report Pandera produces for a drifted batch.

The drifted fixture simulates a classic upstream drift: an amount arrives as
a currency string, a status leaves the enum, a customer_id goes missing,
one order_id duplicates, and an unexpected column appears. ``lazy=True``
collects every failure in one pass instead of stopping at the first.
"""

from pathlib import Path

import pandas as pd
import pandera.pandas as pa

from validate_batch import schema

FIXTURE = Path(__file__).resolve().parent.parent / "fixtures" / "orders_drifted.csv"

df = pd.read_csv(FIXTURE)

try:
    schema.validate(df, lazy=True)
    print("validation passed (unexpected)")
except pa.errors.SchemaErrors as e:
    report = e.failure_cases
    print(f"rejected: {len(report)} failure cases in one pass\n")
    print(report[["column", "check", "failure_case", "index"]].to_string())

    checks = report["check"].astype(str)
    schema_level = report["column"].isna()
    coercion = checks.str.startswith("coerce_dtype")
    data_errors = checks.str.startswith(("field_uniqueness", "isin"))
    restated = ~(schema_level | coercion | data_errors)
    print("\nhow to read it:")
    print(f"  schema drift:     {int(schema_level.sum())} (unexpected or missing columns)")
    print(f"  coercion:         {int(coercion.sum())} (root causes: fix these first)")
    print(f"  restated noise:   {int(restated.sum())} (same uncoerced values failing again)")
    print(f"  data violations:  {int(data_errors.sum())} (real rule breaks)")
