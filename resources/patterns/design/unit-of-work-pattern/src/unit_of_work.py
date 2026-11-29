"""Unit of Work pattern over Python's built-in sqlite3.

Tracks new/dirty/deleted objects in memory and writes them in a single
atomic commit — one round trip, all-or-nothing. Includes an identity map
so the same row always resolves to the same object instance.

Run:  python unit_of_work.py
"""
import sqlite3
from dataclasses import dataclass
from enum import Enum, auto
from typing import Any, Dict, List


class ChangeAction(Enum):
    INSERT = auto()
    UPDATE = auto()
    DELETE = auto()


@dataclass
class Change:
    entity: Any
    action: ChangeAction


class UnitOfWork:
    def __init__(self, connection: sqlite3.Connection):
        self._conn = connection
        self._changes: List[Change] = []
        # Identity map: one object instance per database row
        self._identity_map: Dict[int, Any] = {}
        self._committed = False

    def get_user(self, user_id: int):
        # Same row always resolves to the same in-memory object
        if user_id in self._identity_map:
            return self._identity_map[user_id]
        row = self._conn.execute(
            "SELECT id, name, email FROM users WHERE id = ?", (user_id,)
        ).fetchone()
        if row is None:
            return None
        user = User(row[1], row[2])
        user.id = row[0]
        self._identity_map[user_id] = user
        return user

    def register_new(self, entity):
        self._changes.append(Change(entity, ChangeAction.INSERT))

    def register_dirty(self, entity):
        # Avoid tracking the same entity as dirty twice
        if not any(c.entity is entity and c.action == ChangeAction.UPDATE for c in self._changes):
            self._changes.append(Change(entity, ChangeAction.UPDATE))

    def register_deleted(self, entity):
        self._changes.append(Change(entity, ChangeAction.DELETE))

    def commit(self):
        if self._committed:
            raise RuntimeError("Already committed")
        try:
            for change in self._changes:
                if change.action == ChangeAction.INSERT:
                    self._insert(change.entity)
                elif change.action == ChangeAction.UPDATE:
                    self._update(change.entity)
                elif change.action == ChangeAction.DELETE:
                    self._delete(change.entity)
            self._conn.commit()
            self._committed = True
        except Exception:
            self._conn.rollback()
            raise

    def _insert(self, entity):
        cursor = self._conn.execute(
            "INSERT INTO users (name, email) VALUES (?, ?)",
            (entity.name, entity.email),
        )
        entity.id = cursor.lastrowid
        self._identity_map[entity.id] = entity

    def _update(self, entity):
        self._conn.execute(
            "UPDATE users SET name = ?, email = ? WHERE id = ?",
            (entity.name, entity.email, entity.id),
        )

    def _delete(self, entity):
        self._conn.execute("DELETE FROM users WHERE id = ?", (entity.id,))
        self._identity_map.pop(entity.id, None)


# Domain model — knows nothing about SQL or the connection
class User:
    def __init__(self, name: str, email: str):
        self.id = None
        self.name = name
        self.email = email


def main():
    conn = sqlite3.connect(":memory:")
    conn.execute(
        "CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT, email TEXT)"
    )

    uow = UnitOfWork(conn)
    alice = User("Alice", "alice@example.com")
    bob = User("Bob", "bob@example.com")

    uow.register_new(alice)
    uow.register_new(bob)
    uow.commit()
    print(f"Committed in one transaction: Alice id={alice.id}, Bob id={bob.id}")

    # Identity map: fetching the same row twice returns the same object
    uow2 = UnitOfWork(conn)
    first = uow2.get_user(alice.id)
    second = uow2.get_user(alice.id)
    assert first is second, "identity map should return the same instance"
    print(f"Identity map: get_user({alice.id}) returned the same object twice")

    # Rollback demo: a failing change leaves nothing behind
    uow3 = UnitOfWork(conn)
    uow3.register_new(User("Carol", "carol@example.com"))
    uow3._changes.append(Change(object(), ChangeAction.UPDATE))  # will fail inside commit
    try:
        uow3.commit()
    except Exception as exc:
        count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        print(f"Rollback on failure ({type(exc).__name__}): users table still has {count} rows")


if __name__ == "__main__":
    main()
