"""Static checks for copyable database examples."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_mongo_example_separates_read_and_write_concern() -> None:
    source = (ROOT / "examples" / "mongo_consistency.js").read_text(encoding="utf-8")

    assert ".readConcern('linearizable')" in source
    assert "writeConcern: { w: 'majority'" in source
    assert "find({ userId: userId })\n  .readConcern('local')\n  .readPref('secondaryPreferred')" in source
    assert ".writeConcern(" not in source


def test_mongo_inline_core_is_verbatim_in_annotated_example() -> None:
    core = (ROOT / "examples" / "mongo_consistency.core.js").read_text(encoding="utf-8")
    annotated = (ROOT / "examples" / "mongo_consistency.js").read_text(encoding="utf-8")

    for snippet in core.strip().split("\n\n"):
        assert snippet in annotated


def test_postgresql_inline_core_is_verbatim_in_annotated_example() -> None:
    core = (ROOT / "examples" / "postgresql-consistency.core.conf").read_text(encoding="utf-8")
    annotated = (ROOT / "examples" / "postgresql.conf").read_text(encoding="utf-8")

    assert core.strip() in annotated
