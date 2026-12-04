"""Reproduce a lost update and the version-check fix, on a real database.

SQLite is enough: UPDATE ... WHERE id=? AND version=? is plain SQL and
rowcount semantics are identical on PostgreSQL/MySQL.

Run: python lost_update_demo.py
"""
import os
import sqlite3

DB = os.path.join(os.path.dirname(__file__), "lost_update_demo.db")
if os.path.exists(DB):
    os.remove(DB)


def conn():
    c = sqlite3.connect(DB)
    c.execute("PRAGMA journal_mode=WAL")
    return c


def seed():
    c = conn()
    c.execute(
        "CREATE TABLE IF NOT EXISTS products"
        " (id INTEGER PRIMARY KEY, name TEXT, price REAL, version INTEGER)"
    )
    c.execute("DELETE FROM products")
    c.execute("INSERT INTO products VALUES (1, 'Widget', 100.00, 3)")
    c.commit()
    c.close()


def row(c):
    return c.execute(
        "SELECT price, version FROM products WHERE id = 1"
    ).fetchone()


seed()
print("seed    products: (id=1, name='Widget', price=100.00, version=3)")

# --- part 1: no version check -> silent lost update ---
a, b = conn(), conn()
print()
print("client A reads -> price=100.00, version=3   (user form: set price=150.00)")
print("client B reads -> price=100.00, version=3   (nightly job: price = price * 1.10)")
print()
print("--- without a version check ---")

cur = a.execute("UPDATE products SET price = 150.00 WHERE id = 1")
a.commit()
print(f"A: UPDATE products SET price=150.00 WHERE id=1              -> {cur.rowcount} row, committed")

cur = b.execute("UPDATE products SET price = 100.00 * 1.10 WHERE id = 1")
b.commit()
print(f"B: UPDATE products SET price=110.00 WHERE id=1              -> {cur.rowcount} row, committed")

final = row(conn())
print(f"final: price={final[0]:.2f}   <- A's write is gone and nobody noticed")

# --- part 2: same race with a version check ---
seed()
a, b = conn(), conn()
print()
print("--- with a version check ---")

cur = a.execute(
    "UPDATE products SET price = 150.00, version = version + 1"
    " WHERE id = 1 AND version = 3"
)
a.commit()
print(f"A: UPDATE ... SET price=150.00, version=version+1 WHERE id=1 AND version=3 -> {cur.rowcount} row")

cur = b.execute(
    "UPDATE products SET price = 100.00 * 1.10, version = version + 1"
    " WHERE id = 1 AND version = 3"
)
print(f"B: UPDATE ... SET price=110.00, version=version+1 WHERE id=1 AND version=3 -> {cur.rowcount} rows  CONFLICT")

fresh = row(b)
print(f"B re-reads -> price={fresh[0]:.2f}, version={fresh[1]}")

cur = b.execute(
    "UPDATE products SET price = ?, version = version + 1"
    " WHERE id = 1 AND version = ?",
    (round(fresh[0] * 1.10, 2), fresh[1]),
)
b.commit()
print(f"B: UPDATE ... SET price=165.00, version=version+1 WHERE id=1 AND version=4 -> {cur.rowcount} row")

final = row(conn())
print(f"final: price={final[0]:.2f}, version={final[1]}  <- both updates counted")
