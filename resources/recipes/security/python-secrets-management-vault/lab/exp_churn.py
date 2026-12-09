"""Cost of dynamic credential generation: latency per generate, N samples."""
import json
import statistics
import time
import hvac

def main() -> None:
    client = hvac.Client(url="http://vault:8200", token="root")
    samples = []
    leases = []
    n = 30
    for _ in range(n):
        t0 = time.monotonic()
        creds = client.read("database/creds/app-readonly")
        samples.append((time.monotonic() - t0) * 1000)
        leases.append(creds["lease_id"])
    for lease in leases:
        client.sys.revoke_lease(lease)

    stats = {
        "n": n,
        "min_ms": round(min(samples), 1),
        "median_ms": round(statistics.median(samples), 1),
        "mean_ms": round(statistics.mean(samples), 1),
        "p90_ms": round(sorted(samples)[int(n * 0.9) - 1], 1),
        "max_ms": round(max(samples), 1),
    }
    lines = [
        "dynamic credential generation latency, n=30, vault dev + postgres 16 on docker desktop",
        f"min:    {stats['min_ms']} ms",
        f"median: {stats['median_ms']} ms",
        f"mean:   {stats['mean_ms']} ms",
        f"p90:    {stats['p90_ms']} ms",
        f"max:    {stats['max_ms']} ms",
        "",
        f"at median latency and 1 credential per app start: negligible.",
        f"at 1 credential per REQUEST with ttl=60s: every request pays ~{stats['median_ms']:.0f} ms + postgres CREATE ROLE churn.",
    ]
    print("\n".join(lines))
    with open("/evidence/churn.txt", "w") as f:
        f.write("\n".join(lines) + "\n")
    with open("/evidence/churn.json", "w") as f:
        json.dump({"stats": stats, "samples_ms": [round(s, 1) for s in samples]}, f, indent=2)

if __name__ == "__main__":
    main()
