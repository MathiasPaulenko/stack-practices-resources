"""Per-query timing evidence: naive vs correct rotation under load.

Hammers the pool with SELECT 1 through a credential rotation and records the
timestamp and outcome of every query — once with the naive pattern (mutate
engine.url) and once with the creator-callable pattern. Writes
evidence/pool_timeline.json for the chart.
"""
import json
import threading
import time
import hvac
import psycopg2
from sqlalchemy import create_engine, text

def creds(client):
    c = client.read("database/creds/app-readonly")
    return c["data"]["username"], c["data"]["password"], c["lease_id"]

def hammer(engine, seconds, t0, events):
    stop = time.monotonic() + seconds
    while time.monotonic() < stop:
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
                events.append({"t_ms": round((time.monotonic() - t0) * 1000, 1), "ok": True})
        except Exception:
            events.append({"t_ms": round((time.monotonic() - t0) * 1000, 1), "ok": False})
        time.sleep(0.03)

def run_lane(client, naive, out):
    u1, p1, lease1 = creds(client)
    if naive:
        engine = create_engine(f"postgresql+psycopg2://{u1}:{p1}@postgres:5432/appdb", pool_size=2)
    else:
        holder = {"u": u1, "p": p1, "lease": lease1}
        def connect():
            return psycopg2.connect(dbname="appdb", host="postgres", user=holder["u"], password=holder["p"])
        engine = create_engine("postgresql+psycopg2://", creator=connect, pool_size=2)

    events = []
    t0 = time.monotonic()
    window = 2.5
    t = threading.Thread(target=hammer, args=(engine, window, t0, events))
    t.start()
    time.sleep(0.5)

    u2, p2, lease2 = creds(client)
    rotate_ms = round((time.monotonic() - t0) * 1000, 1)
    if naive:
        engine.url = engine.url.set(username=u2, password=p2)
    else:
        holder["u"], holder["p"], holder["lease"] = u2, p2, lease2
    engine.dispose()
    client.sys.revoke_lease(lease1)
    revoke_ms = round((time.monotonic() - t0) * 1000, 1)

    t.join()
    total_ms = round((time.monotonic() - t0) * 1000, 1)
    ok = sum(1 for e in events if e["ok"])
    err = len(events) - ok
    first_error_ms = next((e["t_ms"] for e in events if not e["ok"]), None)
    out.append({
        "pattern": "naive" if naive else "creator",
        "rotate_ms": rotate_ms, "revoke_ms": revoke_ms, "total_ms": total_ms,
        "queries": len(events), "ok": ok, "errors": err,
        "first_error_ms": first_error_ms, "events": events,
    })
    engine.dispose()
    client.sys.revoke_lease(lease2)
    if not naive:
        client.sys.revoke_lease(holder["lease"])
    return ok, err

def main() -> None:
    client = hvac.Client(url="http://vault:8200", token="root")
    lanes = []
    ok1, err1 = run_lane(client, True, lanes)
    time.sleep(1)
    ok2, err2 = run_lane(client, False, lanes)
    print(f"naive lane:   {ok1} ok, {err1} errors")
    print(f"creator lane: {ok2} ok, {err2} errors")
    with open("/evidence/pool_timeline.json", "w") as f:
        json.dump({"window_note": "timestamps ms since lane start; rotation at ~500ms", "lanes": lanes}, f, indent=1)

if __name__ == "__main__":
    main()
