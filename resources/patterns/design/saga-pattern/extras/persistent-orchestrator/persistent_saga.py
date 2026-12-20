"""Persistent saga orchestrator backed by sqlite3.

The state tables mirror the production shape from the article: one row per saga
instance plus an audit row per completed step. If the process dies while
compensating, ``resume`` reloads the completed steps and finishes the undo path.

Run: python persistent_saga.py   (no dependencies)
"""

from __future__ import annotations

import sqlite3
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Iterable


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class Step:
    name: str
    action: Callable[[dict], None]
    compensation: Callable[[dict], None]


class SagaStateStore:
    def __init__(self, path: str | Path):
        self.connection = sqlite3.connect(str(path))
        self.connection.row_factory = sqlite3.Row
        self.migrate()

    def migrate(self) -> None:
        self.connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS saga_state (
                saga_id TEXT PRIMARY KEY,
                order_id TEXT NOT NULL,
                saga_type TEXT NOT NULL,
                current_step TEXT,
                status TEXT NOT NULL,
                error TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                completed_at TEXT
            );
            CREATE TABLE IF NOT EXISTS saga_steps (
                saga_id TEXT NOT NULL,
                step_name TEXT NOT NULL,
                step_status TEXT NOT NULL,
                error TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                PRIMARY KEY (saga_id, step_name)
            );
            """
        )
        self.connection.commit()

    def create_saga(self, order_id: str, saga_type: str) -> str:
        saga_id = str(uuid.uuid4())
        now = utc_now()
        self.connection.execute(
            """INSERT INTO saga_state
               (saga_id, order_id, saga_type, status, created_at, updated_at)
               VALUES (?, ?, ?, 'STARTED', ?, ?)""",
            (saga_id, order_id, saga_type, now, now),
        )
        self.connection.commit()
        return saga_id

    def update_state(self, saga_id: str, status: str, step: str | None = None, error: str | None = None) -> None:
        completed_at = utc_now() if status in {"COMPLETED", "COMPENSATED", "FAILED"} else None
        self.connection.execute(
            """UPDATE saga_state
               SET status = ?, current_step = COALESCE(?, current_step),
                   error = COALESCE(?, error), updated_at = ?, completed_at = COALESCE(?, completed_at)
               WHERE saga_id = ?""",
            (status, step, error, utc_now(), completed_at, saga_id),
        )
        self.connection.commit()

    def upsert_step(self, saga_id: str, step: str, status: str, error: str | None = None) -> None:
        now = utc_now()
        self.connection.execute(
            """INSERT INTO saga_steps (saga_id, step_name, step_status, error, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?)
               ON CONFLICT(saga_id, step_name)
               DO UPDATE SET step_status = excluded.step_status,
                             error = excluded.error,
                             updated_at = excluded.updated_at""",
            (saga_id, step, status, error, now, now),
        )
        self.connection.commit()

    def completed_steps(self, saga_id: str) -> list[str]:
        rows = self.connection.execute(
            """SELECT step_name FROM saga_steps
               WHERE saga_id = ? AND step_status = 'COMPLETED'
               ORDER BY created_at ASC""",
            (saga_id,),
        ).fetchall()
        return [row["step_name"] for row in rows]

    def stuck_sagas(self, older_than_minutes: int = 5) -> list[sqlite3.Row]:
        cutoff = (datetime.now(timezone.utc) - timedelta(minutes=older_than_minutes)).isoformat()
        return self.connection.execute(
            """SELECT * FROM saga_state
               WHERE status IN ('RUNNING', 'COMPENSATING') AND updated_at < ?
               ORDER BY updated_at ASC""",
            (cutoff,),
        ).fetchall()

    def state(self, saga_id: str) -> sqlite3.Row:
        return self.connection.execute(
            "SELECT * FROM saga_state WHERE saga_id = ?", (saga_id,)
        ).fetchone()

    def close(self) -> None:
        self.connection.close()


class PersistentSagaOrchestrator:
    def __init__(self, store: SagaStateStore, steps: Iterable[Step]):
        self.store = store
        self.steps = list(steps)
        self.steps_by_name = {step.name: step for step in self.steps}

    def execute(self, order_id: str, context: dict) -> str:
        saga_id = self.store.create_saga(order_id, "order-fulfillment")
        for step in self.steps:
            self.store.update_state(saga_id, "RUNNING", step.name)
            try:
                step.action(context)
                self.store.upsert_step(saga_id, step.name, "COMPLETED")
            except Exception as exc:
                self.store.upsert_step(saga_id, step.name, "FAILED", str(exc))
                self.store.update_state(saga_id, "COMPENSATING", step.name, str(exc))
                self.compensate(saga_id, context)
                return saga_id
        self.store.update_state(saga_id, "COMPLETED")
        return saga_id

    def compensate(self, saga_id: str, context: dict) -> None:
        completed = self.store.completed_steps(saga_id)
        for step_name in reversed(completed):
            step = self.steps_by_name[step_name]
            try:
                step.compensation(context)
                self.store.upsert_step(saga_id, step_name, "COMPENSATED")
            except Exception as exc:
                self.store.upsert_step(saga_id, step_name, "COMPENSATION_FAILED", str(exc))
                self.store.update_state(saga_id, "FAILED", step_name, str(exc))
                return
        self.store.update_state(saga_id, "COMPENSATED")

    def resume(self, saga_id: str, context: dict) -> None:
        state = self.store.state(saga_id)
        if state is None:
            raise KeyError(f"unknown saga {saga_id}")
        if state["status"] == "COMPENSATING":
            self.compensate(saga_id, context)


def demo_steps(calls: list[str]) -> list[Step]:
    return [
        Step(
            "reserve_inventory",
            lambda ctx: calls.append("reserve_inventory"),
            lambda ctx: calls.append("release_inventory"),
        ),
        Step(
            "charge_payment",
            lambda ctx: (_ for _ in ()).throw(RuntimeError("Payment declined")),
            lambda ctx: calls.append("refund_payment"),
        ),
    ]


if __name__ == "__main__":
    database = Path("saga-demo.db")
    if database.exists():
        database.unlink()
    store = SagaStateStore(database)
    calls: list[str] = []
    orchestrator = PersistentSagaOrchestrator(store, demo_steps(calls))
    saga_id = orchestrator.execute("order-1001", {"order_id": "order-1001"})
    print("calls:", " -> ".join(calls))
    print("status:", store.state(saga_id)["status"])
    store.close()
    database.unlink()
