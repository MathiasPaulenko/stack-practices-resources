"""Identity Map anti-example — the bug the pattern prevents, reproduced.

Source: https://stackpractices.com/patterns/identity-map-pattern/

Run: python without_map.py
Expected output: the second save silently erases the first one's rename.
"""

import sqlite3


class User:
    def __init__(self, user_id: int, name: str, email: str):
        self.id = user_id
        self.name = name
        self.email = email

    def __repr__(self):
        return f"User(id={self.id}, name='{self.name}')"


class NaiveUserMapper:
    """Same mapper as identity_map.py minus the IdentityMap: every find
    builds a fresh object, so two callers can hold diverging copies."""

    def __init__(self, connection: sqlite3.Connection):
        self._conn = connection

    def find_by_id(self, user_id: int) -> User | None:
        row = self._conn.execute(
            "SELECT id, name, email FROM users WHERE id = ?", (user_id,)
        ).fetchone()
        if row:
            return User(user_id=row["id"], name=row["name"], email=row["email"])
        return None

    def save(self, user: User) -> None:
        self._conn.execute(
            "UPDATE users SET name = ?, email = ? WHERE id = ?",
            (user.name, user.email, user.id),
        )
        self._conn.commit()


if __name__ == "__main__":
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT, email TEXT)")
    conn.execute("INSERT INTO users (name, email) VALUES ('Alice', 'alice@example.com')")

    mapper = NaiveUserMapper(conn)

    # Two parts of the same transaction load the same row.
    user1 = mapper.find_by_id(1)
    user2 = mapper.find_by_id(1)
    print(f"user1 is user2 -> {user1 is user2}")  # False: two objects, one row

    # Part A edits its copy and saves.
    user1.name = "Alice Renamed"
    mapper.save(user1)

    # Part B still holds the pre-edit object and saves later.
    mapper.save(user2)

    final = conn.execute("SELECT name FROM users WHERE id = 1").fetchone()["name"]
    print(f"UPDATE from part A wrote 'Alice Renamed'")
    print(f"final name in users: '{final}'")  # 'Alice' — part B overwrote it
