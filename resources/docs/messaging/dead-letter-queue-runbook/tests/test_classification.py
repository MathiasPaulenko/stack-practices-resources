import argparse
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from dlq_ops import classify_payload, count_dispositions, disposition_for, load_fixtures
from dlq_replay_tool import input_fingerprint, load_state, save_state, select_records


def test_fixture_dispositions_are_two_replay_three_discard_one_hold():
    fixtures = load_fixtures()
    assert count_dispositions(fixtures) == {"replay": 2, "discard": 3, "hold": 1}


def test_classifier_uses_explicit_failure_category():
    payload = {"failure": {"category": "duplicate_risk", "error": "timeout but provider state unknown"}}
    assert classify_payload(payload) == "duplicate_risk"
    assert disposition_for(classify_payload(payload)) == "hold"


def test_classifier_falls_back_to_error_shape():
    assert classify_payload({"failure": {"error": "payments API timeout"}}) == "transient_outage"
    assert classify_payload({"failure": {"error": "payload malformed contract violation"}}) == "poison_payload"
    assert classify_payload({"failure": {"error": "fraud rejected"}}) == "business_rejection"


def test_select_records_filters_category_and_completed_state():
    records = [
        {"message_id": "a", "category": "transient_outage"},
        {"message_id": "b", "category": "transient_outage"},
        {"message_id": "c", "category": "poison_payload"},
    ]
    args = argparse.Namespace(categories="transient_outage", disposition="replay", batch_size=2, completed={"a"})
    selected = select_records(records, args)
    assert [record["message_id"] for record in selected] == ["b"]


def test_select_records_batch_size_limits_execution_slice():
    records = [
        {"message_id": "a", "category": "transient_outage"},
        {"message_id": "b", "category": "schema_mismatch_fixed"},
    ]
    args = argparse.Namespace(categories="", disposition="replay", batch_size=1, completed=set())
    selected = select_records(records, args)
    assert [record["message_id"] for record in selected] == ["a"]


def test_state_file_round_trips_completed_ids(tmp_path):
    export = tmp_path / "backlog.jsonl"
    export.write_text('{"message_id":"a"}\n', encoding="utf-8")
    state = tmp_path / "state.json"
    fingerprint = input_fingerprint(export)

    save_state(state, {"a"}, fingerprint)

    assert load_state(state, fingerprint) == {"a"}


def test_state_file_refuses_mismatched_input(tmp_path):
    export = tmp_path / "backlog.jsonl"
    export.write_text('{"message_id":"a"}\n', encoding="utf-8")
    state = tmp_path / "state.json"
    fingerprint = input_fingerprint(export)
    save_state(state, {"a"}, fingerprint)

    export.write_text('{"message_id":"changed"}\n', encoding="utf-8")

    with pytest.raises(ValueError, match="refusing to resume"):
        load_state(state, input_fingerprint(export))
