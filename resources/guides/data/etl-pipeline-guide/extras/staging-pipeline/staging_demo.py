# staging_demo.py — end-to-end database-staging ETL demo on SQLite.
# Seeds a fake source table and runs the pipeline twice to prove idempotency.
# Usage: python staging_demo.py
import pandas as pd
from sqlalchemy import create_engine, text

from staging_etl_pipeline import ETLPipeline

SOURCE_ROWS = [
    (1, "  Alice@Example.COM ", "Alice", "Smith", "active", "2026-01-01", "2026-07-01"),
    (2, "bob@example.com", "Bob", "Jones", "inactive", "2026-01-02", "2026-07-02"),
    (3, "carol@example.com", "Carol", "Diaz", "active", "2026-01-03", "2026-07-03"),
    (2, "bob@example.com", "Bob", "Jones", "inactive", "2026-01-02", "2026-07-02"),  # dup
]

COLS = ["id", "email", "first_name", "last_name", "status", "created_at", "updated_at"]


def seed_source(engine):
    df = pd.DataFrame(SOURCE_ROWS, columns=COLS)
    df.to_sql("customers", engine, index=False, if_exists="replace")


def main():
    source = create_engine("sqlite:///demo_source.db")
    staging = create_engine("sqlite:///demo_staging.db")
    warehouse = create_engine("sqlite:///demo_warehouse.db")

    seed_source(source)

    # The target table must exist for the delete+insert upsert
    with warehouse.begin() as conn:
        conn.execute(text("DROP TABLE IF EXISTS customers"))
    pd.DataFrame(columns=COLS + ["is_active", "full_name"]).to_sql(
        "customers", warehouse, index=False
    )

    print("\n=== Run 1 ===")
    result1 = ETLPipeline(source, staging, warehouse).run("customers", "customers")

    print("\n=== Run 2 (re-run must be idempotent) ===")
    result2 = ETLPipeline(source, staging, warehouse).run("customers", "customers")

    final = pd.read_sql("SELECT id, email, full_name, is_active FROM customers ORDER BY id", warehouse)
    print("\nWarehouse contents:")
    print(final.to_string(index=False))
    assert len(final) == 3, "idempotency failed: duplicate rows after re-run"
    print(f"\nRuns {result1['run_id']} / {result2['run_id']} — 3 rows, no duplicates.")


if __name__ == "__main__":
    main()
