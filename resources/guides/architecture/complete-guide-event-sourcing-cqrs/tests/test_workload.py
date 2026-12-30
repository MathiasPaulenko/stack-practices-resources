from lab.measure import percentile
from lab.workload import (
    canonical_json,
    fold_payload,
    initial_state,
    latest_snapshot_version,
    make_events,
    state_through,
)


def test_payload_size_is_deterministic_and_close_to_target() -> None:
    event = make_events("stream-a", 1, 256)[0]
    assert len(canonical_json(event.data)) == 256
    repeat = make_events("stream-a", 1, 256)[0]
    assert event.event_id == repeat.event_id
    assert event.data == repeat.data


def test_snapshot_version_tracks_completed_batches() -> None:
    assert latest_snapshot_version(7, 20) == -1
    assert latest_snapshot_version(123, 20) == 119
    assert latest_snapshot_version(997, 100) == 899
    assert latest_snapshot_version(4997, 500) == 4499


def test_snapshot_plus_tail_folds_to_full_state() -> None:
    events = make_events("stream-a", 123, 256)
    snapshot_version = latest_snapshot_version(123, 20)
    state = state_through(events, snapshot_version)
    for event in events[snapshot_version + 1 :]:
        state = fold_payload(state, event.data)
    assert state == state_through(events, 122)
    assert state["eventCount"] == 123


def test_percentile_interpolates() -> None:
    assert percentile([10.0], 95) == 10.0
    assert percentile([1.0, 3.0], 50) == 2.0
    assert round(percentile([1.0, 2.0, 100.0], 95), 1) == 90.2
