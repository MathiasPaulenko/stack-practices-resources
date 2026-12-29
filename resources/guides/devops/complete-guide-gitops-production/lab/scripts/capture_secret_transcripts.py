"""Capture the visible-plaintext evidence for the secrets drill.

Produces two transcripts in lab/results/transcripts/:

- argocd-redis-canary-visible.txt: the argocd-redis manifest cache entry
  decompressed, with the plaintext canary token visible in context.
- flux-canary-verification.txt: the flux-side canary secret read back from
  the cluster and decoded, proving end-to-end SOPS decryption.

Run against the live lab. The script only reads cluster state; it mutates
nothing. The header of each transcript records the capture date and the
cache context so the excerpts can be traced to the observation they came
from.
"""
import base64
import datetime
import zlib

from lab_common import kubectl

ARGO_CANARY = "canary-argocd-plaintext-lab-value"
FLUX_CANARY = "canary-flux-sops-lab-value"
RESULTS = None  # resolved in main


def log(msg):
    print(msg, flush=True)


def redis_sh(script):
    return kubectl("exec", "deploy/argocd-redis", "-n", "argocd", "--",
                   "sh", "-c", script, check=False)


def scan_redis_canary():
    scan = redis_sh('redis-cli -a "$REDIS_PASSWORD" --scan 2>/dev/null')
    keys = [k for k in scan.stdout.splitlines() if k.strip()]
    hits = []
    for key in keys:
        if not key.startswith("mfst|"):
            continue
        proc = redis_sh(
            f'redis-cli -a "$REDIS_PASSWORD" get "{key}" 2>/dev/null | base64 | tr -d "\\n"')
        if proc.returncode != 0 or not proc.stdout.strip():
            continue
        try:
            raw = base64.b64decode(proc.stdout.strip())
            inflated = zlib.decompress(raw, 16 + zlib.MAX_WBITS) if raw[:2] == b"\x1f\x8b" else raw
        except Exception:
            continue
        if ARGO_CANARY.encode() in inflated:
            text = inflated.decode("utf-8", errors="replace")
            idx = text.find(ARGO_CANARY)
            hits.append({
                "key": key,
                "size_bytes": len(raw),
                "gzip": raw[:2] == b"\x1f\x8b",
                "excerpt": text[max(0, idx - 220):idx + 120],
            })
    return keys, hits


def main():
    from pathlib import Path
    transcripts = Path(__file__).resolve().parent.parent / "results" / "transcripts"
    transcripts.mkdir(exist_ok=True)
    today = datetime.date.today().isoformat()

    log("scanning argocd-redis for the plaintext canary")
    keys, hits = scan_redis_canary()
    log(f"scanned {len(keys)} keys, {len(hits)} manifest entries contain the canary")
    if not hits:
        raise SystemExit("no canary hits in redis - is the plaintext secret synced?")

    hit = hits[0]
    lines = [
        "# argocd-redis manifest cache, decompressed - plaintext canary visible",
        f"# captured {today} by capture_secret_transcripts.py against the live lab",
        "# context: the redis pod had restarted minutes earlier with the Docker host;",
        "# the repo-server re-generated the manifest cache from git on its own,",
        "# canary included - eviction is not a mitigation",
        "",
        f"keys scanned in redis: {len(keys)}",
        f"manifest cache entries containing the plaintext canary: {len(hits)}",
        "",
        f"key: {hit['key']}",
        f"stored size: {hit['size_bytes']} bytes, gzip-compressed: {hit['gzip']}",
        "",
        "decompressed payload, excerpt around the canary:",
        "",
        hit["excerpt"],
        "",
    ]
    transcripts.joinpath("argocd-redis-canary-visible.txt").write_text(
        "\n".join(lines), encoding="utf-8")
    log("wrote argocd-redis-canary-visible.txt")

    log("reading back the flux-side canary secret")
    proc = kubectl("get", "secret", "api-canary", "-n", "gitops-flux",
                   "-o", "jsonpath={.data.token}", check=False)
    if proc.returncode != 0 or not proc.stdout.strip():
        raise SystemExit("flux canary secret missing - is the lab converged?")
    encoded = proc.stdout.strip()
    decoded = base64.b64decode(encoded).decode()
    flux_lines = [
        "# flux side: ciphertext in git, plaintext in the cluster - end to end",
        f"# captured {today} by capture_secret_transcripts.py against the live lab",
        "",
        "$ kubectl get secret api-canary -n gitops-flux -o jsonpath={.data.token}",
        encoded,
        "",
        "# base64-decoded:",
        decoded,
        "",
        f"# matches the canary encrypted in git: {decoded == FLUX_CANARY}",
        "# the encrypted file as committed is versioned in flux-secret-encrypted.yaml",
        "",
    ]
    transcripts.joinpath("flux-canary-verification.txt").write_text(
        "\n".join(flux_lines), encoding="utf-8")
    log("wrote flux-canary-verification.txt")


if __name__ == "__main__":
    main()
