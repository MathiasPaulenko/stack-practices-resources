"""Low-level persistence. In production this writes to SQL;
here it keeps rows in memory so the lab can count inserts."""


class OrderDatabase:
    def __init__(self):
        self.rows: list[dict] = []

    def insert(self, row: dict) -> None:
        self.rows.append(row)
