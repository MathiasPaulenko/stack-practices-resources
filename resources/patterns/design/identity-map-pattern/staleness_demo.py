"""Identity Map staleness — a long-lived map serves data another writer moved.

Source: https://stackpractices.com/patterns/identity-map-pattern/

Run: python staleness_demo.py
Expected output: while the same map lives, conn A keeps handing out the
pre-update object; a fresh map sees the committed change immediately.
"""

import os
import sqlite3
import tempfile

from identity_map import IdentityMap, UserMapper


if __name__ == "__main__":
    # A real temp file so two connections behave like two writers.
    fd, path = tempfile.mkstemp(suffix=".sqlite")
    os.close(fd)

    conn_a = sqlite3.connect(path)
    conn_a.row_factory = sqlite3.Row
    conn_a.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT, email TEXT)")
    conn_a.execute("INSERT INTO users (name, email) VALUES ('Alice', 'alice@example.com')")
    conn_a.commit()

    mapper = UserMapper(conn_a, IdentityMap())
    user = mapper.find_by_id(1)

    # Another writer commits while our map is still alive.
    conn_b = sqlite3.connect(path)
    conn_b.execute("UPDATE users SET name = 'Alice Updated' WHERE id = 1")
    conn_b.commit()
    conn_b.close()

    same_user = mapper.find_by_id(1)
    print(f"after conn B commits, find_by_id(1) returns name='{same_user.name}'")
    print(f"same object as before the commit -> {same_user is user}")

    # What the database actually holds vs what the map serves.
    conn_c = sqlite3.connect(path)
    real = conn_c.execute("SELECT name FROM users WHERE id = 1").fetchone()[0]
    conn_c.close()
    print(f"name committed in the db         -> '{real}'")

    # A fresh map — i.e., a new unit of work — sees the new state.
    fresh = UserMapper(conn_a, IdentityMap())
    print(f"find via a fresh IdentityMap     -> name='{fresh.find_by_id(1).name}'")

    conn_a.close()
    os.unlink(path)
