"""Deterministic event payloads and folding logic for the laboratory."""
from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass
from typing import Any

EVENT_NAMESPACE = uuid.UUID("7a26a3d4-31f7-4f67-947f-7d24f6b49c16")


@dataclass(frozen=True)
class LabEvent:
    event_id: uuid.UUID
    stream_id: str
    stream_version: int
    event_type: str
    data: dict[str, Any]
    metadata: dict[str, Any]

    def data_bytes(self) -> bytes:
        return canonical_json(self.data)

    def metadata_bytes(self) -> bytes:
        return canonical_json(self.metadata)


def canonical_json(value: dict[str, Any]) -> bytes:
    return json.dumps(value, separators=(",", ":"), sort_keys=True).encode("utf-8")


def deterministic_uuid(*parts: object) -> uuid.UUID:
    return uuid.uuid5(EVENT_NAMESPACE, ":".join(str(part) for part in parts))


def padding(seed: str, length: int) -> str:
    if length <= 0:
        return ""
    source = hashlib.sha256(seed.encode("utf-8")).hexdigest()
    repeats = (length // len(source)) + 1
    return (source * repeats)[:length]


def event_payload(stream_id: str, version: int, payload_bytes: int) -> dict[str, Any]:
    amount = ((version * 37 + len(stream_id) * 11) % 997) - 498
    if amount == 0:
        amount = 91
    payload: dict[str, Any] = {
        "accountId": stream_id,
        "amountCents": amount,
        "currency": "USD",
        "operation": "adjustment" if version % 7 else "correction",
        "pad": "",
        "sequence": version,
    }
    base_length = len(canonical_json(payload))
    payload["pad"] = padding(f"{stream_id}:{version}:{payload_bytes}", payload_bytes - base_length)
    return payload


def make_events(
    stream_id: str,
    length: int,
    payload_bytes: int,
    start_version: int = 0,
    id_scope: str = "bench",
) -> list[LabEvent]:
    events: list[LabEvent] = []
    for offset in range(length):
        version = start_version + offset
        data = event_payload(stream_id, version, payload_bytes)
        events.append(
            LabEvent(
                event_id=deterministic_uuid(id_scope, stream_id, version, payload_bytes),
                stream_id=stream_id,
                stream_version=version,
                event_type="LedgerEntryCorrected" if version % 7 == 0 else "LedgerEntryRecorded",
                data=data,
                metadata={"causationId": f"lab-{stream_id}", "schemaVersion": 1},
            )
        )
    return events


def initial_state() -> dict[str, int]:
    return {"balanceCents": 0, "eventCount": 0, "lastSequence": -1}


def fold_payload(state: dict[str, int], payload: dict[str, Any] | str | bytes) -> dict[str, int]:
    if isinstance(payload, bytes):
        decoded = json.loads(payload.decode("utf-8"))
    elif isinstance(payload, str):
        decoded = json.loads(payload)
    else:
        decoded = payload
    return {
        "balanceCents": state["balanceCents"] + int(decoded["amountCents"]),
        "eventCount": state["eventCount"] + 1,
        "lastSequence": int(decoded["sequence"]),
    }


def state_through(events: list[LabEvent], version: int) -> dict[str, int]:
    state = initial_state()
    for event in events:
        if event.stream_version <= version:
            state = fold_payload(state, event.data)
    return state


def latest_snapshot_version(stream_length: int, cadence: int) -> int:
    if cadence <= 0 or stream_length < cadence:
        return -1
    completed_batches = stream_length // cadence
    if completed_batches == 0:
        return -1
    return completed_batches * cadence - 1


def bench_stream_name(backend: str, payload_class: str, stream_length: int) -> str:
    return f"bench-{backend}-{payload_class}-{stream_length}"
