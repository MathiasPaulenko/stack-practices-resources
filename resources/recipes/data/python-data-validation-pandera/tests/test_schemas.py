"""Tests for the Pandera validation examples.

These double as the CI-gate pattern: schemas are tested against fixtures
that are valid on purpose and fixtures that are broken on purpose.
Run with: python -m pytest tests/ -v
"""

import subprocess
import sys
import warnings
from pathlib import Path

import pandas as pd
import pytest
import pandera.pandas as pa

from validate_batch import schema
from pipeline_gate import input_schema, process_orders, split_valid_invalid

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "fixtures"
EXAMPLES = ROOT / "examples"


# --- the schema contract itself ---

def test_valid_fixture_passes():
    df = pd.read_csv(FIXTURES / "orders_valid.csv")
    validated = schema.validate(df)
    assert len(validated) == 8


def test_drifted_fixture_collects_all_failures():
    df = pd.read_csv(FIXTURES / "orders_drifted.csv")
    with pytest.raises(pa.errors.SchemaErrors) as exc_info:
        schema.validate(df, lazy=True)
    checks = exc_info.value.failure_cases["check"].astype(str)
    assert checks.str.contains("column_in_schema").any()
    assert checks.str.startswith("coerce_dtype").sum() == 2
    assert checks.str.startswith("field_uniqueness").sum() == 2
    assert checks.str.startswith("isin").any()


def test_known_bad_rows_are_rejected():
    """A schema that can't catch bad data is worse than no schema."""
    df = pd.DataFrame(
        {
            "order_id": [1001, 1001],  # duplicate
            "customer_id": [501, 502],
            "order_date": pd.to_datetime(["2026-01-05", "2026-01-05"]),
            "amount": [249.90, -10.0],  # negative
            "status": ["completed", "refunded"],  # outside enum
            "quantity": [2, 1],
        }
    )
    with pytest.raises(pa.errors.SchemaError):
        schema.validate(df)


# --- the pipeline gate ---

def test_quarantine_split_separates_bad_rows():
    batch = pd.DataFrame(
        {"order_id": [1001, 1002, 1003], "amount": [249.90, -50.00, 1250.00]}
    )
    valid, quarantined = split_valid_invalid(batch, input_schema)
    assert valid["order_id"].tolist() == [1001, 1003]
    assert quarantined["order_id"].tolist() == [1002]


def test_pipeline_output_has_tax_column():
    df = pd.DataFrame({"order_id": [1001], "amount": [100.0]})
    result = process_orders(df)
    assert "amount_with_tax" in result.columns
    assert result["amount_with_tax"].iloc[0] == pytest.approx(121.0)


# --- every example script runs end to end ---

@pytest.mark.parametrize(
    "script",
    ["validate_batch.py", "failure_report.py", "pipeline_gate.py", "polars_validation.py", "polars_lazyframe_trap.py", "hypothesis_check.py"],
)
def test_example_script_runs(script):
    result = subprocess.run(
        [sys.executable, script],
        cwd=EXAMPLES,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr


# --- API traps, asserted so they can't silently come back ---

def test_check_unique_still_does_not_exist():
    """Older snippets use Check.unique(); in 0.37 uniqueness is a Column argument."""
    with pytest.raises(AttributeError):
        pa.Check.unique()


def test_check_not_nullable_still_does_not_exist():
    with pytest.raises(AttributeError):
        pa.Check.not_nullable()


def test_legacy_import_warns():
    code = "import warnings; warnings.simplefilter('error'); import pandera as pa; import pandas as pd; pa.DataFrameSchema({'a': pa.Column(int)})"
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert result.returncode != 0
    assert "FutureWarning" in result.stderr

def test_polars_lazyframe_data_checks_silently_skip():
    """Verified trap: validating a polars LazyFrame never runs data-level checks.

    Structural violations (extra columns, dtypes) raise because pandera can
    check them from metadata alone, but duplicates and range violations flow
    through collect() untouched. Validate eager frames. If a future pandera
    fixes this, the failure here is the signal to update the page.
    """
    import polars as pl
    from pandera.polars import Check as PLCheck
    from pandera.polars import Column as PLColumn
    from pandera.polars import DataFrameSchema as PLDataFrameSchema

    pl_schema = PLDataFrameSchema(
        {"order_id": PLColumn(int, checks=PLCheck.gt(0), unique=True)},
        strict=True,
    )
    bad = pl.DataFrame({"order_id": [1, 1, -5]})

    with pytest.raises(Exception):
        pl_schema.validate(bad)

    collected = pl_schema.validate(bad.lazy()).collect()
    assert collected["order_id"].to_list() == [1, 1, -5]

