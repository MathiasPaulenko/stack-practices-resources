"""Identity Map with a composite primary key — the key is a tuple.

Source: https://stackpractices.com/patterns/identity-map-pattern/

Run: python composite_key.py
Expected output: the compound key (order_id, line_no) keeps identity; keying
by a non-unique column silently merges different rows.
"""

import sqlite3


class OrderLine:
    def __init__(self, order_id: int, line_no: int, sku: str, qty: int):
        self.order_id = order_id
        self.line_no = line_no
        self.sku = sku
        self.qty = qty

    def __repr__(self):
        return f"OrderLine({self.order_id}, {self.line_no}, '{self.sku}')"


class KeyedIdentityMap:
    """The caller declares the key instead of the map guessing 'id'."""

    def __init__(self):
        self._map = {}

    def get(self, entity_type, key):
        return self._map.get(entity_type, {}).get(key)

    def add(self, entity_type, key, entity):
        self._map.setdefault(entity_type, {})[key] = entity


class OrderLineMapper:
    def __init__(self, connection: sqlite3.Connection, identity_map: KeyedIdentityMap):
        self._conn = connection
        self._map = identity_map

    def find(self, order_id: int, line_no: int) -> OrderLine | None:
        key = (order_id, line_no)  # the compound key is a plain tuple
        cached = self._map.get(OrderLine, key)
        if cached:
            return cached
        row = self._conn.execute(
            "SELECT order_id, line_no, sku, qty FROM order_lines "
            "WHERE order_id = ? AND line_no = ?",
            (order_id, line_no),
        ).fetchone()
        if not row:
            return None
        line = OrderLine(row["order_id"], row["line_no"], row["sku"], row["qty"])
        self._map.add(OrderLine, key, line)
        return line


if __name__ == "__main__":
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute(
        "CREATE TABLE order_lines (order_id INT, line_no INT, sku TEXT, qty INT)"
    )
    conn.execute("INSERT INTO order_lines VALUES (100, 1, 'KB-87', 2)")
    conn.execute("INSERT INTO order_lines VALUES (100, 2, 'MS-01', 1)")
    conn.execute("INSERT INTO order_lines VALUES (200, 1, 'KB-87', 5)")

    mapper = OrderLineMapper(conn, KeyedIdentityMap())

    a = mapper.find(100, 1)
    b = mapper.find(100, 1)
    print(f"find(100, 1) twice same instance -> {a is b}")
    print(f"find(200, 1) is a different line -> {mapper.find(200, 1)}")

    # The wrong key collapses rows: order_id alone is not unique here.
    bad = KeyedIdentityMap()
    bad.add(OrderLine, 100, mapper.find(100, 1))
    bad.add(OrderLine, 100, mapper.find(100, 2))  # overwrites line 1's slot
    print(f"map keyed by order_id keeps line -> {bad.get(OrderLine, 100)}")
