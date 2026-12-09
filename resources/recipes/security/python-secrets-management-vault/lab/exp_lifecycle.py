"""Dynamic credential lifecycle end to end, with pg_roles evidence at each step."""
import json
import time
import hvac
import psycopg2

def admin_conn():
    return psycopg2.connect(dbname="appdb", host="postgres", user="postgres", password="postgres-admin-pw")

def lookup_role(conn, rolname):
    with conn.cursor() as cur:
        cur.execute("SELECT rolname, rolvaliduntil FROM pg_roles WHERE rolname = %s", (rolname,))
        row = cur.fetchone()
    return row

def main() -> None:
    out = []
    log = out.append
    client = hvac.Client(url="http://vault:8200", token="root")
    admin = admin_conn()

    log("== step 1: generate dynamic credential ==")
    t0 = time.monotonic()
    creds = client.read("database/creds/app-readonly")
    gen_ms = (time.monotonic() - t0) * 1000
    lease_id = creds["lease_id"]
    username = creds["data"]["username"]
    log(f"lease_id:        {lease_id}")
    log(f"lease_duration:  {creds['lease_duration']}s")
    log(f"username:        {username}")
    log(f"generation took: {gen_ms:.1f} ms")

    row = lookup_role(admin, username)
    log(f"pg_roles row:    rolname={row[0]}  rolvaliduntil={row[1]}")

    log("")
    log("== step 2: connect with the credential and run a query ==")
    conn = psycopg2.connect(dbname="appdb", host="postgres", user=username, password=creds["data"]["password"])
    with conn.cursor() as cur:
        cur.execute("SELECT current_user, now()")
        log(f"query result:    {cur.fetchone()}")
    conn.close()

    log("")
    log("== step 3: renew the lease and watch VALID UNTIL move ==")
    before = lookup_role(admin, username)
    renewal = client.sys.renew_lease(lease_id, increment="30m")
    time.sleep(1)  # let the extension hit postgres
    after = lookup_role(admin, username)
    log(f"renewed lease:   +{renewal['lease_duration']}s granted by vault")
    log(f"VALID UNTIL before: {before[1]}")
    log(f"VALID UNTIL after:  {after[1]}")
    log(f"moved forward:   {(after[1] - before[1]).total_seconds():.0f}s")

    log("")
    log("== step 4: revoke the lease, role disappears ==")
    client.sys.revoke_lease(lease_id)
    time.sleep(1)
    row = lookup_role(admin, username)
    log(f"pg_roles lookup after revoke: {row}")
    try:
        conn = psycopg2.connect(dbname="appdb", host="postgres", user=username, password=creds["data"]["password"], connect_timeout=3)
        log("connect after revoke: SUCCESS (unexpected)")
        conn.close()
    except psycopg2.OperationalError as e:
        log(f"connect after revoke: {type(e).__name__}: {str(e).strip().splitlines()[0]}")

    print("\n".join(out))
    with open("/evidence/lifecycle.txt", "w") as f:
        f.write("\n".join(out) + "\n")
    with open("/evidence/lifecycle.json", "w") as f:
        json.dump({
            "generated_username": username,
            "lease_duration_s": creds["lease_duration"],
            "generation_ms": round(gen_ms, 1),
            "valid_until_before_renewal": str(before[1]),
            "valid_until_after_renewal": str(after[1]),
        }, f, indent=2)

if __name__ == "__main__":
    main()
