"""Measure what Pandera validation costs on valid data.

Answers one question: how much wall time does validation add, so you can
decide between full validation, sampling, or moving checks elsewhere.

Configurations compared:

- ``pandas-builtin``: the orders schema with vectorized built-in checks.
- ``pandas-custom-elementwise``: same schema plus a two-decimal-places rule
  written the way most people write it first, element by element.
- ``pandas-custom-vectorized``: the same rule vectorized over the series.
- ``polars-builtin``: the same contract on a Polars frame.

Methodology: one warm-up plus 5 timed repetitions per configuration and
size, in-process, same generated data for every configuration. The data is
valid on purpose: this measures the cost you pay on the happy path, which
is the cost that matters for the full-vs-sample decision. Raw repetitions
and medians land in ``results/benchmark-results.json``; ``measured_at`` is
stamped once and never overwritten on re-runs.
"""

import json
import platform
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import pandera.pandas as pa
import pandera.polars as pa_pl
import polars as pl
from pandera.pandas import Check as PdCheck
from pandera.pandas import Column as PdColumn
from pandera.pandas import DataFrameSchema as PdSchema
from pandera.polars import Check as PlCheck
from pandera.polars import Column as PlColumn
from pandera.polars import DataFrameSchema as PlSchema

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results" / "benchmark-results.json"

SIZES = [10_000, 100_000, 1_000_000]
REPETITIONS = 5
CONFIGS = [
    "pandas-builtin",
    "pandas-custom-vectorized",
    "pandas-custom-elementwise",
    "polars-builtin",
]


def make_frame(rows: int) -> pd.DataFrame:
    rng = np.random.default_rng(42)
    return pd.DataFrame(
        {
            "order_id": np.arange(1, rows + 1),
            "customer_id": rng.integers(1, 5000, rows),
            "amount": rng.uniform(5, 2000, rows).round(2),
            "quantity": rng.integers(1, 10, rows),
        }
    )


def pandas_schema(custom: str | None) -> PdSchema:
    amount_checks = [PdCheck.ge(0), PdCheck.le(100_000)]
    if custom == "elementwise":
        amount_checks.append(
            PdCheck(lambda x: round(x, 2) == x, element_wise=True, error="max two decimals")
        )
    elif custom == "vectorized":
        amount_checks.append(
            PdCheck(lambda s: s.round(2) == s, element_wise=False, error="max two decimals")
        )
    return PdSchema(
        {
            "order_id": PdColumn(int, checks=PdCheck.gt(0), unique=True),
            "customer_id": PdColumn(int),
            "amount": PdColumn(float, checks=amount_checks),
            "quantity": PdColumn(int, checks=PdCheck.ge(1)),
        },
        strict=True,
        coerce=True,
    )


def polars_schema() -> PlSchema:
    return PlSchema(
        {
            "order_id": PlColumn(int, checks=PlCheck.gt(0), unique=True),
            "customer_id": PlColumn(int),
            "amount": PlColumn(float, checks=[PlCheck.ge(0), PlCheck.le(100_000)]),
            "quantity": PlColumn(int, checks=PlCheck.ge(1)),
        },
        strict=True,
    )


def time_once(fn) -> float:
    start = time.perf_counter()
    fn()
    return time.perf_counter() - start


def main() -> None:
    runs = []
    for rows in SIZES:
        pdf = make_frame(rows)
        pdf_for_custom = pdf.copy()
        pldf = pl.from_pandas(pdf)

        validators = {
            "pandas-builtin": (pandas_schema(None), pdf),
            "pandas-custom-vectorized": (pandas_schema("vectorized"), pdf_for_custom),
            "pandas-custom-elementwise": (pandas_schema("elementwise"), pdf_for_custom),
            "polars-builtin": (polars_schema(), pldf),
        }

        for config in CONFIGS:
            schema, frame = validators[config]
            schema.validate(frame)  # warm-up
            for rep in range(1, REPETITIONS + 1):
                seconds = time_once(lambda: schema.validate(frame))
                runs.append(
                    {
                        "config": config,
                        "rows": rows,
                        "repetition": rep,
                        "wall_seconds": round(seconds, 6),
                    }
                )
                print(f"{config} rows={rows} rep={rep}: {seconds * 1000:.1f} ms")

    medians = {}
    for config in CONFIGS:
        for rows in SIZES:
            times = sorted(
                r["wall_seconds"] for r in runs if r["config"] == config and r["rows"] == rows
            )
            medians[f"{config}@{rows}"] = round(times[len(times) // 2], 6)

    payload = {
        "methodology": {
            "description": (
                "Median of 5 in-process timed repetitions after one warm-up, "
                "same generated valid data for every configuration. Data is "
                "valid on purpose: this measures happy-path cost, which is "
                "what the full-vs-sample decision pays on every batch."
            ),
            "sizes": SIZES,
            "repetitions_per_config": REPETITIONS,
            "data_shape": "order_id unique int, customer_id int, amount float, quantity int",
        },
        "environment": {
            "platform": platform.platform(),
            "python": platform.python_version(),
            "cpu_count": platform.os.cpu_count() if hasattr(platform, "os") else None,
            "pandera": pa.__version__ if hasattr(pa, "__version__") else None,
            "pandas": pd.__version__,
            "polars": pl.__version__,
        },
        "runs": runs,
        "medians_seconds": medians,
    }

    import os
    payload["environment"]["cpu_count"] = os.cpu_count()
    import pandera
    payload["environment"]["pandera"] = pandera.__version__

    if RESULTS.exists():
        existing = json.loads(RESULTS.read_text(encoding="utf-8"))
        payload["measured_at"] = existing.get("measured_at")
    if not payload.get("measured_at"):
        payload["measured_at"] = datetime.now(timezone.utc).isoformat()

    # reorder so measured_at leads
    payload = {"measured_at": payload["measured_at"], **{k: v for k, v in payload.items() if k != "measured_at"}}
    RESULTS.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"\nwrote {RESULTS}")


if __name__ == "__main__":
    main()
