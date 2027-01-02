"""Measure cache-key fragmentation with a deterministic synthetic edge workload."""

from __future__ import annotations

import csv
import json
import random
from collections import Counter
from pathlib import Path
from urllib.parse import parse_qsl, urlencode

ROOT = Path(__file__).parent
OUTPUT_DIR = ROOT / "outputs"
SEED = 20270102
REQUEST_COUNT = 50_000
ASSET_COUNT = 240
TRACKING_PARAMS = {"utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term", "fbclid", "gclid", "msclkid"}


def build_workload(seed: int = SEED, request_count: int = REQUEST_COUNT, asset_count: int = ASSET_COUNT) -> list[dict[str, str]]:
    rng = random.Random(seed)
    assets = [f"/assets/app-{index % 3}/bundle-{index:03d}.js" for index in range(asset_count)]
    weights = [1 / (index + 1) ** 1.08 for index in range(asset_count)]
    rows: list[dict[str, str]] = []

    for request_index in range(request_count):
        path = rng.choices(assets, weights=weights, k=1)[0]
        query_pairs: list[tuple[str, str]] = []
        roll = rng.random()
        if roll < 0.24:
            query_pairs.extend(
                [
                    ("utm_source", rng.choice(["newsletter", "reddit", "slack", "x", "linkedin", "blog", "partner", "email"])),
                    ("utm_medium", rng.choice(["email", "social", "referral", "cpc", "community", "organic"])),
                    ("utm_campaign", rng.choice(["launch", "docs", "q1", "retention", "webinar", "release"])),
                ]
            )
            if rng.random() < 0.42:
                query_pairs.append(("fbclid", f"{rng.getrandbits(48):012x}"))
        elif roll < 0.31:
            query_pairs = [("a", "1"), ("b", "2")]
            if rng.random() < 0.5:
                query_pairs.reverse()

        cookie = ""
        if rng.random() < 0.38:
            cookie = f"session=user-{rng.randrange(300)}"
        elif rng.random() < 0.025:
            cookie = f"session=anon-{request_index}"

        rows.append({"path": path, "query": urlencode(query_pairs), "cookie": cookie})
    return rows


def canonical_query(query: str, sort_params: bool, strip_tracking: bool) -> str:
    pairs = parse_qsl(query, keep_blank_values=True)
    if strip_tracking:
        pairs = [(key, value) for key, value in pairs if key not in TRACKING_PARAMS]
    if sort_params:
        pairs.sort()
    return urlencode(pairs)


def cache_key(row: dict[str, str], policy: str) -> str:
    path = row["path"]
    query = row["query"]
    if policy == "raw-query+cookie":
        return f"{path}?{query}|cookie={row['cookie']}"
    if policy == "raw-query":
        return f"{path}?{query}"
    if policy == "sorted-query":
        return f"{path}?{canonical_query(query, sort_params=True, strip_tracking=False)}"
    if policy == "strip-tracking":
        return f"{path}?{canonical_query(query, sort_params=True, strip_tracking=True)}"
    if policy == "ignore-all-query":
        return path
    raise ValueError(f"unknown policy: {policy}")


POLICIES = ("raw-query+cookie", "raw-query", "sorted-query", "strip-tracking", "ignore-all-query")


def simulate(rows: list[dict[str, str]]) -> dict[str, dict[str, float | int]]:
    results: dict[str, dict[str, float | int]] = {}
    for policy in POLICIES:
        seen: set[str] = set()
        key_counts: Counter[str] = Counter()
        for row in rows:
            key = cache_key(row, policy)
            key_counts[key] += 1
            seen.add(key)
        entries = len(seen)
        hits = len(rows) - entries
        results[policy] = {
            "requests": len(rows),
            "cache_entries": entries,
            "origin_fetches": entries,
            "cache_hits": hits,
            "hit_ratio": round(hits / len(rows), 6),
            "largest_entry_reuse": max(key_counts.values()),
        }
    return results


def simulate_progression(rows: list[dict[str, str]], checkpoint: int = 1000) -> dict[str, object]:
    final_entry_counts = {policy: len({cache_key(row, policy) for row in rows}) for policy in POLICIES}
    first_request_reaching_final = {policy: None for policy in POLICIES}
    seen = {policy: set() for policy in POLICIES}
    series = {policy: [] for policy in POLICIES}

    for request_index, row in enumerate(rows, start=1):
        for policy in POLICIES:
            seen[policy].add(cache_key(row, policy))
            if first_request_reaching_final[policy] is None and len(seen[policy]) == final_entry_counts[policy]:
                first_request_reaching_final[policy] = request_index

        if request_index % checkpoint == 0:
            for policy in POLICIES:
                entries = len(seen[policy])
                series[policy].append(
                    {
                        "requests": request_index,
                        "origin_fetches": entries,
                        "cache_hits": request_index - entries,
                        "hit_ratio": round((request_index - entries) / request_index, 6),
                    }
                )

    return {
        "checkpoint_requests": checkpoint,
        "first_request_reaching_final_entries": first_request_reaching_final,
        "series": series,
    }


def write_outputs(results: dict[str, dict[str, float | int]]) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    json_path = OUTPUT_DIR / "cache-key-results.json"
    csv_path = OUTPUT_DIR / "cache-key-results.csv"
    payload = {
        "methodology": {
            "seed": SEED,
            "requests": REQUEST_COUNT,
            "asset_count": ASSET_COUNT,
            "model": "single logical edge cache with no eviction; each first-seen cache key causes one origin fetch",
        },
        "results": results,
    }
    json_path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["policy", "requests", "cache_entries", "origin_fetches", "cache_hits", "hit_ratio", "largest_entry_reuse"])
        writer.writeheader()
        for policy, row in results.items():
            writer.writerow({"policy": policy, **row})


def write_progression_outputs(rows: list[dict[str, str]]) -> dict[str, object]:
    progression = simulate_progression(rows)
    payload = {
        "methodology": {
            "seed": SEED,
            "requests": REQUEST_COUNT,
            "asset_count": ASSET_COUNT,
            "checkpoint_requests": progression["checkpoint_requests"],
            "model": "single logical edge cache with no eviction; cumulative origin fetches are first-seen cache keys",
        },
        "first_request_reaching_final_entries": progression["first_request_reaching_final_entries"],
        "series": progression["series"],
    }
    progression_json = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    (OUTPUT_DIR / "cache-key-progression.json").write_text(progression_json, encoding="utf-8")
    with (OUTPUT_DIR / "cache-key-progression.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["policy", "requests", "origin_fetches", "cache_hits", "hit_ratio"])
        writer.writeheader()
        for policy, points in progression["series"].items():
            for point in points:
                writer.writerow({"policy": policy, **point})
    return progression


def main() -> int:
    rows = build_workload()
    results = simulate(rows)
    write_outputs(results)
    write_progression_outputs(rows)
    for policy, row in results.items():
        print(f"{policy}: entries={row['cache_entries']} hits={row['cache_hits']} hit_ratio={row['hit_ratio']:.4%}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
