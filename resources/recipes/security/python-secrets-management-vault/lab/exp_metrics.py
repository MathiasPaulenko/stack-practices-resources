"""What /v1/sys/metrics actually exposes in a dev server, before/after credential activity."""
import requests

TOKEN = "root"
BASE = "http://vault:8200"

def scrape():
    r = requests.get(f"{BASE}/v1/sys/metrics", params={"format": "prometheus"}, headers={"X-Vault-Token": TOKEN})
    return r.status_code, r.text

def interesting(text):
    keep = []
    for line in text.splitlines():
        if line.startswith("#"):
            continue
        name = line.split("{")[0].split(" ")[0]
        if any(k in name for k in ("core.unsealed", "token.creation", "token_store", "expire.num_leases", "database", "runtime.alloc", "runtime.total_gc")):
            keep.append(line)
    return keep

def main() -> None:
    out = []
    log = out.append
    code, text = scrape()
    log(f"GET /v1/sys/metrics?format=prometheus -> HTTP {code}, {len(text.splitlines())} lines")
    log("")
    log("selected lines matching core/token/lease/database/runtime:")
    hits = interesting(text)
    for h in hits[:40]:
        log(f"  {h[:160]}")
    if not hits:
        log("  (no matches — metric names differ from expectations)")
    print("\n".join(out))
    with open("/evidence/metrics_excerpt.txt", "w") as f:
        f.write("\n".join(out) + "\n")
    with open("/evidence/metrics_full.txt", "w") as f:
        f.write(text)

if __name__ == "__main__":
    main()
