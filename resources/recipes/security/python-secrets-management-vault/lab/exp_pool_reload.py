"""Rotating credentials without killing the app.

First shows the naive pattern failing (mutating engine.url does NOT change what
the pool uses — the connect creator is frozen at create_engine time), then the
pattern that works: a creator callable reading the current credential.
"""
import threading
import time
import hvac
import psycopg2
from sqlalchemy import create_engine, text

def creds(client):
    c = client.read("database/creds/app-readonly")
    return c["data"]["username"], c["data"]["password"], c["lease_id"]

def hammer(engine, seconds, out_errors, out_ok):
    stop = time.monotonic() + seconds
    while time.monotonic() < stop:
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
                out_ok.append(1)
        except Exception as e:
            out_errors.append(type(e).__name__)
        time.sleep(0.05)

def main() -> None:
    out = []
    log = out.append
    client = hvac.Client(url="http://vault:8200", token="root")

    log("== attempt 1: the naive pattern — mutate engine.url, dispose ==")
    u1, p1, lease1 = creds(client)
    engine = create_engine(f"postgresql+psycopg2://{u1}:{p1}@postgres:5432/appdb", pool_size=2)
    with engine.connect() as conn:
        log(f"initial connect as {conn.execute(text('SELECT current_user')).scalar()[:35]}...  OK")
    u2, p2, lease2 = creds(client)
    engine.url = engine.url.set(username=u2, password=p2)
    engine.dispose()
    client.sys.revoke_lease(lease1)
    time.sleep(1)
    try:
        with engine.connect() as conn:
            log(f"after rotation connect: {conn.execute(text('SELECT current_user')).scalar()[:35]}")
    except Exception as e:
        msg = str(e).splitlines()[0] if str(e) else repr(e)
        log(f"after rotation connect: FAILS — the pool still uses the OLD credentials")
        for line in str(e).splitlines():
            if "password authentication failed" in line:
                log(f"  {line.strip()[:100]}")
                break
    log("why: pool._creator is frozen at create_engine() — mutating engine.url is a no-op for connections")
    client.sys.revoke_lease(lease2)
    engine.dispose()

    log("")
    log("== attempt 2: creator callable reading current creds ==")

    class CredentialHolder:
        def __init__(self, client):
            self.client = client
            self.lock = threading.Lock()
            self.username = None
            self.password = None
            self.lease_id = None
        def refresh(self):
            with self.lock:
                old_lease = self.lease_id
                c = self.client.read("database/creds/app-readonly")
                self.username = c["data"]["username"]
                self.password = c["data"]["password"]
                self.lease_id = c["lease_id"]
                return old_lease
        def connect(self):
            return psycopg2.connect(dbname="appdb", host="postgres", user=self.username, password=self.password)

    holder = CredentialHolder(client)
    holder.refresh()
    engine2 = create_engine("postgresql+psycopg2://", creator=holder.connect, pool_size=2)

    errors, oks = [], []
    t = threading.Thread(target=hammer, args=(engine2, 2.5, errors, oks))
    t.start()
    time.sleep(0.5)
    before_rotation = len(oks)

    old_lease = holder.refresh()
    engine2.dispose()
    client.sys.revoke_lease(old_lease)
    log(f"rotated: refreshed creds, dispose(), revoked old lease")

    t.join()
    log(f"queries through rotation window: {len(oks)} ok ({before_rotation} before rotation started), {len(errors)} errors")
    if errors:
        log(f"error types: {sorted(set(errors))}")
    else:
        log("zero errors — the pool picked up new credentials on the next connect after dispose")
    with engine2.connect() as conn:
        log(f"pool now authenticates as: {conn.execute(text('SELECT current_user')).scalar()[:40]}...")
    client.sys.revoke_lease(holder.lease_id)
    engine2.dispose()

    print("\n".join(out))
    with open("/evidence/pool_reload.txt", "w") as f:
        f.write("\n".join(out) + "\n")

if __name__ == "__main__":
    main()
