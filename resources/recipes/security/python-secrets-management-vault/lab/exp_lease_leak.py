"""Lease accumulation in a crash loop: what vault_expire_num_leases shows.

Mints 12 credentials without revoking them (what a crash-looping app does)
while scraping the metric every 500ms, then revokes everything. Captures the
time series — including the registration lag between minting and the metric
catching up. Writes evidence/lease_leak.txt and evidence/lease_leak.json.
"""
import json
import re
import threading
import time
import hvac
import requests

def num_leases():
    text = requests.get("http://vault:8200/v1/sys/metrics?format=prometheus").text
    m = re.search(r"^vault_expire_num_leases (\d+)", text, re.M)
    return int(m.group(1)) if m else -1

def main() -> None:
    client = hvac.Client(url="http://vault:8200", token="root")
    out = []
    log = out.append
    series = []   # {t_ms, metric}
    mints = []    # t_ms of each mint
    scraping = {"stop": False}

    t0 = time.monotonic()
    def scrape_loop():
        while not scraping["stop"]:
            series.append({"t_ms": round((time.monotonic() - t0) * 1000), "metric": num_leases()})
            time.sleep(0.5)
    th = threading.Thread(target=scrape_loop)
    th.start()

    log("== crash loop: 12 credentials minted, none revoked ==")
    leases = []
    for i in range(12):
        c = client.read("database/creds/app-readonly")
        leases.append(c["lease_id"])
        mints.append(round((time.monotonic() - t0) * 1000))
    mint_done_ms = round((time.monotonic() - t0) * 1000)
    log(f"12 leases minted in {mint_done_ms}ms — metric at that instant: {series[-1]['metric']}")

    time.sleep(6)  # let the expiration manager catch up
    peak = max(s["metric"] for s in series)
    log(f"after a few seconds the metric catches up: vault_expire_num_leases = {peak}")

    revoke_start_ms = round((time.monotonic() - t0) * 1000)
    for lease in leases:
        client.sys.revoke_lease(lease)
    time.sleep(4)
    scraping["stop"] = True
    th.join()
    final = series[-1]["metric"]
    total_ms = round((time.monotonic() - t0) * 1000)
    log(f"after revoking all 12: {final}")
    log("note: the gauge lags lease creation — registration is asynchronous (sub-second to seconds in dev mode). alert on sustained growth, never on instantaneous readings")

    print("\n".join(out))
    with open("/evidence/lease_leak.txt", "w") as f:
        f.write("\n".join(out) + "\n")
    with open("/evidence/lease_leak.json", "w") as f:
        json.dump({"mints_ms": mints, "mint_done_ms": mint_done_ms,
                   "revoke_start_ms": revoke_start_ms, "total_ms": total_ms,
                   "series": series}, f, indent=1)

if __name__ == "__main__":
    main()
