"""Identity Map — SELECTs issued vs number of find calls, measured sweep.

Source: https://stackpractices.com/patterns/identity-map-pattern/

Run: python queries_dataset.py
Writes data/query_scaling.json — the dataset the page chart is drawn from.
Reuses the instrumented CountingConnection from query_counter.py.
"""

import json
import platform
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from identity_map import IdentityMap, UserMapper
from query_counter import CountingConnection, fresh_db
from without_map import NaiveUserMapper

CALL_COUNTS = [1, 2, 5, 10, 20, 50, 100]

if __name__ == "__main__":
    points = []
    for n in CALL_COUNTS:
        db = fresh_db()
        mapper = UserMapper(db, IdentityMap())
        for _ in range(n):
            mapper.find_by_id(1)
        with_map = db.selects

        db = fresh_db()
        naive = NaiveUserMapper(db)
        for _ in range(n):
            naive.find_by_id(1)
        points.append({"find_calls": n, "selects_with_map": with_map, "selects_without_map": db.selects})

    dataset = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "environment": {
            "python": platform.python_version(),
            "sqlite": sqlite3.sqlite_version,
            "platform": platform.platform(),
        },
        "scenario": "find_by_id(1) N times on a 2-row table; SELECTs counted by CountingConnection",
        "points": points,
    }
    out = Path(__file__).parent / "data" / "query_scaling.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(dataset, indent=2) + "\n", encoding="utf-8")
    for p in points:
        print(f"find_by_id x{p['find_calls']:>3} -> with map {p['selects_with_map']} SELECT | without {p['selects_without_map']} SELECTs")
    print(f"dataset -> {out.relative_to(Path.cwd()) if out.is_relative_to(Path.cwd()) else out}")
