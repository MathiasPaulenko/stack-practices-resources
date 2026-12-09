"""Paced live demo of the revocation experiment, for terminal recording.

Every step executes for real against the lab: real minted credential, real
revocation, real connections. Pauses exist only so a recording is readable.
"""
import time
import hvac
import psycopg2

def main() -> None:
    client = hvac.Client(url="http://vault:8200", token="root")
    print("$ # live demo — revocation does not kill live sessions", flush=True)
    time.sleep(1.4)

    print("$ python demo_revoke.py", flush=True)
    time.sleep(1.0)

    print("[1] mint a dynamic credential and connect to postgres", flush=True)
    c = client.read("database/creds/app-readonly")
    user = c["data"]["username"]
    pw = c["data"]["password"]
    lease = c["lease_id"]
    print(f"    username: {user[:44]}...", flush=True)
    print(f"    lease:    {lease}", flush=True)
    conn = psycopg2.connect(dbname="appdb", host="postgres", user=user, password=pw)
    print("    connected OK", flush=True)
    time.sleep(2.0)

    print("[2] SELECT 1 on the pooled connection:", end=" ", flush=True)
    cur = conn.cursor()
    cur.execute("SELECT 1")
    print(cur.fetchone()[0], "— ok", flush=True)
    time.sleep(1.8)

    print("[3] revoke the lease in vault", flush=True)
    client.sys.revoke_lease(lease)
    print("    lease revoked — vault drops the role from pg_roles", flush=True)
    time.sleep(2.0)

    print("[4] same connection, SELECT 1 again:", end=" ", flush=True)
    cur.execute("SELECT 1")
    print(cur.fetchone()[0], "— STILL WORKS", flush=True)
    print("    (postgres does not terminate already-authenticated sessions)", flush=True)
    time.sleep(2.2)

    print("[5] open a NEW connection with the same credentials:", flush=True)
    time.sleep(0.8)
    try:
        psycopg2.connect(dbname="appdb", host="postgres", user=user, password=pw)
        print("    unexpected: connected?!", flush=True)
    except Exception as e:
        msg = next((ln.strip() for ln in str(e).splitlines() if "password authentication failed" in ln), "connection failed")
        idx = msg.find("FATAL")
        if idx >= 0:
            msg = msg[idx:]
        print(f"    {msg[:54]}...", flush=True)
    print("", flush=True)
    print("    live sessions outlive the lease. new logins die.", flush=True)
    print("    evidence/failures.txt — reproduced whenever you want.", flush=True)
    time.sleep(2.5)

if __name__ == "__main__":
    main()
