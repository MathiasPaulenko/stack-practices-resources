"""Build the deterministic SQLite fixture used by every benchmark.

The same row stream feeds Python, Node and Java so the numbers compare
like with like. Deterministic seed: rerunning produces identical bytes.
"""
import argparse
import random
import sqlite3
import sys
from pathlib import Path

NAMES = [
    "Alice Johnson", "Bob Smith", "Carla García", "Álvaro Núñez", "Zoë Åström",
    "李雷", "Marta Kowalska", "José María de la Peña", "Emma O'Brien", "François L'Écuyer",
]
COMPANIES = [
    "Acme, Inc.", "Initech", "Soylent \"Green\" Corp", "Umbrella, S.A. de C.V.",
    "Hooli", "Stark Industries, LLC", "Wayne Enterprises", "GmbH & Co. KG, München",
]
STREETS = [
    "12 High St\nApt 4", "431B Baker Street", "Calle Mayor, 5, 2ºA",
    "87776 Centennial Rd\nSuite 900", "1 Infinite Loop", "Plaça de la Vila, 3",
]
CITIES = ["Oslo", "Madrid", "Austin", "Kraków", "São Paulo", "Tokyo"]
# Benign formula-leading values: the point is testing sanitization code,
# not shipping anything dangerous. `=1+1` evaluates to 2 in a spreadsheet.
INJECTION_SAMPLES = [
    "=1+1", "+1+1", "-1+1", "@1+1", "\t=1+1", "\r=1+1", "＝1+1",
]


def build(db_path: Path, rows: int) -> None:
    rng = random.Random(42)
    if db_path.exists():
        db_path.unlink()
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA journal_mode=OFF")
    conn.execute("PRAGMA synchronous=OFF")
    conn.execute(
        "CREATE TABLE users ("
        "id INTEGER PRIMARY KEY, name TEXT, email TEXT, company TEXT,"
        " address TEXT, balance REAL, created_at TEXT, notes TEXT)"
    )
    batch = []
    for i in range(1, rows + 1):
        name = rng.choice(NAMES)
        local = name.split()[0].lower().replace("'", "")
        row = (
            i,
            name,
            f"{local}{i}@example.com",
            rng.choice(COMPANIES),
            f"{rng.choice(STREETS)}, {rng.choice(CITIES)}",
            round(rng.uniform(0, 99999), 2),
            f"2026-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}T"
            f"{rng.randint(0, 23):02d}:{rng.randint(0, 59):02d}:00Z",
            rng.choice(INJECTION_SAMPLES) if rng.random() < 0.02 else rng.choice(
                ["ok", "vip customer", "requested quote", "multi\nline note", 'he said "hi"', ""])
        )
        batch.append(row)
        if len(batch) >= 10000:
            conn.executemany("INSERT INTO users VALUES (?,?,?,?,?,?,?,?)", batch)
            batch.clear()
    if batch:
        conn.executemany("INSERT INTO users VALUES (?,?,?,?,?,?,?,?)", batch)
    conn.commit()

    cur = conn.execute("SELECT * FROM users LIMIT 20000")
    widths = [len("|".join("" if v is None else str(v) for v in r).encode("utf-8")) for r in cur]
    size = db_path.stat().st_size
    count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    conn.close()
    print(f"fixture: {db_path.name} rows={count} sqlite_bytes={size} "
          f"avg_row_width_utf8_bytes~{sum(widths) / len(widths):.1f}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--rows", type=int, default=500_000)
    parser.add_argument("--out", default=str(Path(__file__).resolve().parent.parent / "export-fixture.sqlite"))
    args = parser.parse_args()
    build(Path(args.out), args.rows)
