"""PostgreSQL and KurrentDB event-store adapters used by the benchmark harness."""
from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

import psycopg
from kurrentdbclient import KurrentDBClient, NewEvent, StreamState
from kurrentdbclient.exceptions import NotFoundError, WrongCurrentVersionError

from .workload import LabEvent, canonical_json


class ConcurrencyConflictError(Exception):
    """The stream version changed between the decision and the append."""


@dataclass(frozen=True)
class StoredEvent:
    event_id: uuid.UUID
    stream_version: int
    data: dict[str, Any] | str | bytes
    position: int


class BenchStore(Protocol):
    name: str

    def append_events(self, stream_id: str, events: list[LabEvent], expected_version: int) -> None: ...

    def read_stream(self, stream_id: str, from_version: int = 0) -> list[StoredEvent]: ...

    def current_version(self, stream_id: str) -> int: ...

    def reset_stream(self, stream_id: str) -> None: ...

    def clone(self) -> "BenchStore": ...

    def close(self) -> None: ...


class PostgresBenchStore:
    name = "postgresql"

    def __init__(self, dsn: str):
        self.dsn = dsn
        self.conn = psycopg.connect(dsn, autocommit=True)

    def clone(self) -> "PostgresBenchStore":
        return PostgresBenchStore(self.dsn)

    def close(self) -> None:
        self.conn.close()

    def apply_schema(self, schema_path: Path) -> None:
        with self.conn.cursor() as cur:
            cur.execute(schema_path.read_text(encoding="utf-8"))
        self.conn.commit()

    def reset_benchmark_tables(self) -> None:
        with self.conn.cursor() as cur:
            cur.execute("TRUNCATE bench_events, bench_snapshots RESTART IDENTITY")
        self.conn.commit()

    def reset_stream(self, stream_id: str) -> None:
        with self.conn.cursor() as cur:
            cur.execute("DELETE FROM bench_events WHERE stream_id = %s", (stream_id,))
            cur.execute("DELETE FROM bench_snapshots WHERE stream_id = %s", (stream_id,))
        self.conn.commit()

    def current_version(self, stream_id: str) -> int:
        with self.conn.cursor() as cur:
            cur.execute(
                "SELECT COALESCE(MAX(stream_version), -1) FROM bench_events WHERE stream_id = %s",
                (stream_id,),
            )
            return int(cur.fetchone()[0])

    def append_events(self, stream_id: str, events: list[LabEvent], expected_version: int) -> None:
        rows = [
            (
                str(event.event_id),
                stream_id,
                event.stream_version,
                event.event_type,
                canonical_json(event.data).decode("utf-8"),
                canonical_json(event.metadata).decode("utf-8"),
            )
            for event in events
        ]
        try:
            with self.conn.transaction():
                with self.conn.cursor() as cur:
                    cur.execute(
                        "SELECT COALESCE(MAX(stream_version), -1) FROM bench_events WHERE stream_id = %s",
                        (stream_id,),
                    )
                    actual_version = int(cur.fetchone()[0])
                    if actual_version != expected_version:
                        raise ConcurrencyConflictError(
                            f"expected {expected_version}, found {actual_version}"
                        )
                    cur.executemany(
                        """
                        INSERT INTO bench_events
                            (event_id, stream_id, stream_version, event_type, data, metadata)
                        VALUES (%s, %s, %s, %s, %s::jsonb, %s::jsonb)
                        """,
                        rows,
                    )
        except psycopg.errors.UniqueViolation as exc:
            raise ConcurrencyConflictError("duplicate stream version or event id") from exc

    def read_stream(self, stream_id: str, from_version: int = 0) -> list[StoredEvent]:
        with self.conn.cursor() as cur:
            cur.execute(
                """
                SELECT event_id, stream_version, data, global_position
                FROM bench_events
                WHERE stream_id = %s AND stream_version >= %s
                ORDER BY stream_version
                """,
                (stream_id, from_version),
            )
            rows = cur.fetchall()
        return [
            StoredEvent(
                event_id=uuid.UUID(str(row[0])),
                stream_version=int(row[1]),
                data=row[2],
                position=int(row[3]),
            )
            for row in rows
        ]

    def save_snapshot(
        self,
        stream_id: str,
        cadence: int,
        stream_version: int,
        state: dict[str, int],
        payload_bytes: int,
    ) -> None:
        with self.conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO bench_snapshots
                    (stream_id, cadence, stream_version, state, payload_bytes)
                VALUES (%s, %s, %s, %s::jsonb, %s)
                ON CONFLICT (stream_id, cadence) DO UPDATE SET
                    stream_version = EXCLUDED.stream_version,
                    state = EXCLUDED.state,
                    payload_bytes = EXCLUDED.payload_bytes
                """,
                (stream_id, cadence, stream_version, json.dumps(state, separators=(",", ":")), payload_bytes),
            )
        self.conn.commit()

    def load_snapshot(self, stream_id: str, cadence: int) -> tuple[int, dict[str, int]] | None:
        with self.conn.cursor() as cur:
            cur.execute(
                """
                SELECT stream_version, state
                FROM bench_snapshots
                WHERE stream_id = %s AND cadence = %s
                """,
                (stream_id, cadence),
            )
            row = cur.fetchone()
        if row is None:
            return None
        state = row[1] if isinstance(row[1], dict) else json.loads(row[1])
        return int(row[0]), state


class KurrentBenchStore:
    name = "kurrentdb"

    def __init__(self, uri: str):
        self.uri = uri
        self.client = KurrentDBClient(uri)

    def clone(self) -> "KurrentBenchStore":
        return KurrentBenchStore(self.uri)

    def close(self) -> None:
        close = getattr(self.client, "close", None)
        if callable(close):
            close()

    def current_version(self, stream_id: str) -> int:
        try:
            version = self.client.get_current_version(stream_name=stream_id)
        except NotFoundError:
            return -1
        if version == StreamState.NO_STREAM:
            return -1
        return int(version)

    def reset_stream(self, stream_id: str) -> None:
        try:
            version = self.client.get_current_version(stream_name=stream_id)
        except NotFoundError:
            return
        if version == StreamState.NO_STREAM:
            return
        try:
            self.client.delete_stream(stream_name=stream_id, current_version=int(version))
        except (NotFoundError, WrongCurrentVersionError):
            return

    def append_events(self, stream_id: str, events: list[LabEvent], expected_version: int) -> None:
        new_events = [
            NewEvent(
                id=event.event_id,
                type=event.event_type,
                data=event.data_bytes(),
                metadata=event.metadata_bytes(),
            )
            for event in events
        ]
        current_version: int | StreamState = (
            StreamState.NO_STREAM if expected_version == -1 else expected_version
        )
        try:
            self.client.append_to_stream(
                stream_name=stream_id,
                events=new_events,
                current_version=current_version,
            )
        except WrongCurrentVersionError as exc:
            raise ConcurrencyConflictError("wrong current stream version") from exc

    def read_stream(self, stream_id: str, from_version: int = 0) -> list[StoredEvent]:
        try:
            records = self.client.get_stream(stream_name=stream_id, stream_position=from_version)
        except NotFoundError:
            return []
        return [
            StoredEvent(
                event_id=record.id,
                stream_version=int(record.stream_position),
                data=record.data,
                position=int(record.commit_position),
            )
            for record in records
        ]
