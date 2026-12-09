"""What the app actually sees when things break: revoked creds, expired tokens."""
import time
import hvac
import psycopg2

def main() -> None:
    out = []
    log = out.append
    client = hvac.Client(url="http://vault:8200", token="root")

    log("== failure 1: revocation kills live pooled connections ==")
    creds = client.read("database/creds/app-readonly")
    username, password = creds["data"]["username"], creds["data"]["password"]
    lease_id = creds["lease_id"]
    live = psycopg2.connect(dbname="appdb", host="postgres", user=username, password=password)
    with live.cursor() as cur:
        cur.execute("SELECT 1")
        log(f"connection open, SELECT 1 works: {cur.fetchone()}")
    client.sys.revoke_lease(lease_id)
    time.sleep(1)
    log(f"lease revoked: {lease_id}")
    try:
        with live.cursor() as cur:
            cur.execute("SELECT 1")
            log(f"same connection after revoke: SELECT 1 -> {cur.fetchone()} (session survives!)")
    except psycopg2.Error as e:
        log(f"same connection after revoke: {type(e).__name__}: {str(e).strip().splitlines()[0]}")
    try:
        conn2 = psycopg2.connect(dbname="appdb", host="postgres", user=username, password=password, connect_timeout=3)
        conn2.close()
        log("new connection after revoke: SUCCESS (unexpected)")
    except psycopg2.OperationalError as e:
        log(f"new connection after revoke: {type(e).__name__}: {str(e).strip().splitlines()[0]}")

    log("")
    log("== failure 2: expired vault token ==")
    token_resp = client.auth.token.create(policies=["default"], ttl="3s", renewable=False)
    short_client = hvac.Client(url="http://vault:8200", token=token_resp["auth"]["client_token"])
    log(f"token created with ttl=3s: ...{token_resp['auth']['client_token'][-6:]}")
    time.sleep(4)
    try:
        short_client.secrets.kv.v2.read_secret_version(path="app/demo")
        log("read with expired token: SUCCESS (unexpected)")
    except hvac.exceptions.Forbidden as e:
        log(f"read with expired token: hvac.exceptions.Forbidden (HTTP 403): {str(e).strip().splitlines()[0]}")
    except hvac.exceptions.VaultError as e:
        log(f"read with expired token: {type(e).__name__}: {str(e).strip().splitlines()[0]}")

    print("\n".join(out))
    with open("/evidence/failures.txt", "w") as f:
        f.write("\n".join(out) + "\n")

if __name__ == "__main__":
    main()
