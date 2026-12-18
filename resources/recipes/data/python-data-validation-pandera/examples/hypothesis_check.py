"""Statistical validation with a real hypothesis test.

``Hypothesis`` checks are dataframe-level statistical tests, not aggregate
lambdas: here a two-sample t-test asserts that two groups of order amounts
come from distributions with equal means. Requires: pip install
"pandera[pandas,hypotheses]" (the hypotheses extra pulls in scipy).
"""

import numpy as np
import pandas as pd
import pandera.pandas as pa
from pandera.pandas import Column, DataFrameSchema, Hypothesis

schema = DataFrameSchema(
    columns={
        "amount_control": Column(float),
        "amount_treatment": Column(float),
    },
    checks=Hypothesis.two_sample_ttest(
        "amount_control",
        "amount_treatment",
        relationship="equal",
        alpha=0.05,
    ),
)

if __name__ == "__main__":
    rng = np.random.default_rng(42)
    close = pd.DataFrame(
        {
            "amount_control": rng.normal(100, 10, 200),
            "amount_treatment": rng.normal(100.5, 10, 200),
        }
    )
    schema.validate(close)
    print("close means: passed (no significant difference)")

    far = pd.DataFrame(
        {
            "amount_control": rng.normal(100, 10, 200),
            "amount_treatment": rng.normal(110, 10, 200),
        }
    )
    try:
        schema.validate(far)
        print("far means: passed (unexpected)")
    except pa.errors.SchemaError:
        print("far means: rejected (significant difference detected)")
