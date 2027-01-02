from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cache_key_lab import build_workload, cache_key, simulate


def test_query_order_changes_raw_key_but_not_sorted_key():
    first = {"path": "/app.js", "query": "a=1&b=2", "cookie": ""}
    second = {"path": "/app.js", "query": "b=2&a=1", "cookie": ""}

    assert cache_key(first, "raw-query") != cache_key(second, "raw-query")
    assert cache_key(first, "sorted-query") == cache_key(second, "sorted-query")


def test_tracking_values_are_removed_only_by_strip_tracking():
    first = {"path": "/app.js", "query": "utm_source=x&fbclid=abc", "cookie": ""}
    second = {"path": "/app.js", "query": "utm_source=y&fbclid=def", "cookie": ""}

    assert cache_key(first, "sorted-query") != cache_key(second, "sorted-query")
    assert cache_key(first, "strip-tracking") == cache_key(second, "strip-tracking")


def test_cookie_policy_fragments_sessions_and_other_policies_do_not():
    first = {"path": "/app.js", "query": "", "cookie": "session=a"}
    second = {"path": "/app.js", "query": "", "cookie": "session=b"}

    assert cache_key(first, "raw-query+cookie") != cache_key(second, "raw-query+cookie")
    assert cache_key(first, "raw-query") == cache_key(second, "raw-query")


def test_canonical_workload_is_deterministic_and_materially_improves_hit_ratio():
    results = simulate(build_workload())

    assert results["ignore-all-query"]["cache_entries"] == 240
    assert results["ignore-all-query"]["hit_ratio"] > 0.995
    assert results["strip-tracking"]["hit_ratio"] > 0.98
    assert results["raw-query"]["cache_entries"] > results["strip-tracking"]["cache_entries"] * 20
    assert results["raw-query+cookie"]["cache_entries"] >= results["raw-query"]["cache_entries"]
