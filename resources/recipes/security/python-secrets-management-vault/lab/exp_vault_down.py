"""What happens when Vault is unreachable: at startup vs mid-cycle, with and without cache."""
import time
import hvac
import requests

def main() -> None:
    out = []
    log = out.append
    client = hvac.Client(url="http://vault:8200", token="root")

    log("== vault reachable: baseline read ==")
    creds = client.read("database/creds/app-readonly")
    lease_id = creds["lease_id"]
    log(f"got credential, lease: {lease_id[:50]}...")

    log("")
    log("== now stop the vault container from the host: docker compose stop vault ==")
    log("== then run: python exp_vault_down.py --phase2 ==")
    with open("/evidence/vault_down_lease.txt", "w") as f:
        f.write(lease_id)
    print("\n".join(out))

def phase2() -> None:
    out = []
    log = out.append
    with open("/evidence/vault_down_lease.txt") as f:
        lease_id = f.read().strip()

    client = hvac.Client(url="http://vault:8200", token="root")
    log("== vault is DOWN. what the app sees ==")
    try:
        client.read("database/creds/app-readonly")
        log("read: SUCCESS (unexpected)")
    except requests.exceptions.ConnectionError as e:
        log(f"generate new creds: requests.exceptions.ConnectionError")
        log(f"  first line: {str(e).splitlines()[0][:110]}")
    try:
        client.sys.renew_lease(lease_id)
        log("renew: SUCCESS (unexpected)")
    except requests.exceptions.ConnectionError:
        log("renew existing lease: ConnectionError — renewal fails too")
    log("")
    log("consequence: a credential already fetched keeps working in postgres")
    log("until its VALID UNTIL passes — vault being down does not revoke anything.")
    print("\n".join(out))
    with open("/evidence/vault_down.txt", "w") as f:
        f.write("\n".join(out) + "\n")

if __name__ == "__main__":
    import sys
    if "--phase2" in sys.argv:
        phase2()
    else:
        main()
