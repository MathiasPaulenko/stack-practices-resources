"""Identity Map — SQL statements issued, counted.

Source: https://stackpractices.com/patterns/identity-map-pattern/

Run: python query_counter.py
Expected output: with the map, repeated finds issue one SELECT; without it,
every find hits the database.
"""

import sqlite3

from identity_map import IdentityMap, User, UserMapper
from without_map import NaiveUserMapper


class CountingConnection:
    """Thin proxy over sqlite3.Connection that counts SELECT statements."""

    def __init__(self, inner: sqlite3.Connection):
        self._inner = inner
        self.selects = 0

    def execute(self, sql, params=()):
        if sql.lstrip().upper().startswith("SELECT"):
            self.selects += 1
        return self._inner.execute(sql, params)


def fresh_db() -> CountingConnection:
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT, email TEXT)")
    conn.execute("INSERT INTO users (name, email) VALUES ('Alice', 'alice@example.com')")
    conn.execute("INSERT INTO users (name, email) VALUES ('Bob', 'bob@example.com')")
    return CountingConnection(conn)


if __name__ == "__main__":
    # Scenario 1: the same find, ten times.
    db = fresh_db()
    mapper = UserMapper(db, IdentityMap())
    for _ in range(10):
        mapper.find_by_id(1)
    print(f"find_by_id(1) x10 with IdentityMap   -> {db.selects} SELECT")

    db = fresh_db()
    mapper = NaiveUserMapper(db)
    for _ in range(10):
        mapper.find_by_id(1)
    print(f"find_by_id(1) x10 without the map    -> {db.selects} SELECTs")

    # Scenario 2: a collection query already loaded every row.
    db = fresh_db()
    mapper = UserMapper(db, IdentityMap())
    users = mapper.find_all()
    mapper.find_by_id(1)
    mapper.find_by_id(2)
    print(f"find_all() then find_by_id x2        -> {db.selects} SELECT")
    print(f"find_all reused the map for user 1   -> {users[0] is mapper.find_by_id(1)}")
