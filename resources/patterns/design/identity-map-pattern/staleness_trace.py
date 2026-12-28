"""Identity Map staleness — event trace of the two-writer scenario.

Source: https://stackpractices.com/patterns/identity-map-pattern/

Run: python staleness_trace.py
Writes data/staleness_trace.json — the ordered events the page timeline is
drawn from. Same scenario as staleness_demo.py, but every step records the
actor, the action and the value actually observed.
"""

import json
import os
import platform
import sqlite3
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from identity_map import IdentityMap, UserMapper


if __name__ == "__main__":
    fd, path = tempfile.mkstemp(suffix=".sqlite")
    os.close(fd)
    events = []

    conn_a = sqlite3.connect(path)
    conn_a.row_factory = sqlite3.Row
    conn_a.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT, email TEXT)")
    conn_a.execute("INSERT INTO users (name, email) VALUES ('Alice', 'alice@example.com')")
    conn_a.commit()

    mapper = UserMapper(conn_a, IdentityMap())

    user = mapper.find_by_id(1)
    events.append({"actor": "conn_a", "action": "find_by_id(1)", "result": "SELECT + map store", "value": f"name='{user.name}'", "step": 1})

    conn_b = sqlite3.connect(path)
    conn_b.execute("UPDATE users SET name = 'Alice Updated' WHERE id = 1")
    conn_b.commit()
    conn_b.close()
    events.append({"actor": "conn_b", "action": "UPDATE + COMMIT", "result": "external write", "value": "name='Alice Updated'", "step": 2})

    same_user = mapper.find_by_id(1)
    events.append({"actor": "conn_a", "action": "find_by_id(1)", "result": "map hit, 0 SELECT", "value": f"name='{same_user.name}'", "step": 3})
    events.append({"actor": "conn_a", "action": "is same object", "result": "identity check", "value": str(same_user is user), "step": 4})

    conn_c = sqlite3.connect(path)
    real = conn_c.execute("SELECT name FROM users WHERE id = 1").fetchone()[0]
    conn_c.close()
    events.append({"actor": "db", "action": "ground truth", "result": "SELECT outside the map", "value": f"name='{real}'", "step": 5})

    fresh = UserMapper(conn_a, IdentityMap())
    fresh_user = fresh.find_by_id(1)
    events.append({"actor": "conn_a", "action": "find_by_id(1)", "result": "fresh map, SELECT + store", "value": f"name='{fresh_user.name}'", "step": 6})

    conn_a.close()
    os.unlink(path)

    dataset = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "environment": {
            "python": platform.python_version(),
            "sqlite": sqlite3.sqlite_version,
            "platform": platform.platform(),
        },
        "scenario": "conn A's long-lived map keeps serving user 1 while conn B commits an update; a fresh map sees the new state",
        "events": events,
    }
    out = Path(__file__).parent / "data" / "staleness_trace.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(dataset, indent=2) + "\n", encoding="utf-8")
    for e in events:
        print(f"{e['step']}. {e['actor']:>7} | {e['action']:>24} | {e['result']:<22} | {e['value']}")
    print(f"dataset -> {out.relative_to(Path.cwd()) if out.is_relative_to(Path.cwd()) else out}")
