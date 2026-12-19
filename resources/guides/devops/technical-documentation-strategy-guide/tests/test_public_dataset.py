"""Tests for deterministic helpers in the public-repo dataset collector."""

from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COLLECTOR = ROOT / "scripts" / "collect_public_docs_drift.py"


def load_collector():
    spec = importlib.util.spec_from_file_location("collect_public_docs_drift", COLLECTOR)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_even_sample_keeps_first_and_last_without_duplicates() -> None:
    collector = load_collector()

    values = [f"docs/{index:03d}.md" for index in range(101)]
    sample = collector.even_sample(values, 30)

    assert len(sample) == 30
    assert len(set(sample)) == 30
    assert sample[0] == "docs/000.md"
    assert sample[-1] == "docs/100.md"


def test_even_sample_does_not_invent_rows_for_small_inputs() -> None:
    collector = load_collector()

    assert collector.even_sample(["a", "b"], 30) == ["a", "b"]
    assert collector.even_sample([], 30) == []


def test_candidate_window_uses_immutable_creation_order() -> None:
    source = COLLECTOR.read_text(encoding="utf-8")

    assert "sort=created" in source
    assert "sort=updated" not in source
    assert '"candidateSort"' in source


def test_dataset_schema_separates_release_notes_from_other_documentation() -> None:
    source = COLLECTOR.read_text(encoding="utf-8")

    assert "touches_nonrelease_docs" in source
    assert "documentation_files" in source
    assert "nonrelease_cochange_rate" in source
    assert "release_note_files" in source
    assert "all_docs_files" in source
    assert "releaseNoteRule" in source
