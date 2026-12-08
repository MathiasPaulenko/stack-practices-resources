"""Regression checks for the generated connection-pooling evidence."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"

required = [
    "benchmark-results.jsonl",
    "evidence-summary.json",
    "evidence-summary.md",
    "python-exhaustion.txt",
    "node-exhaustion.txt",
    "pooling-measured-impact.svg",
    "pooling-measured-impact-mobile.svg",
    "pooling-measured-impact.es.svg",
    "pooling-measured-impact-mobile.es.svg",
    "pooling-terminal-output.svg",
    "pooling-terminal-output.es.svg",
    "pooling-connection-churn.svg",
    "pooling-connection-churn-mobile.svg",
    "pooling-connection-churn.es.svg",
    "pooling-connection-churn-mobile.es.svg",
    "pooling-http-waterfall.svg",
    "pooling-http-waterfall-mobile.svg",
    "pooling-http-waterfall.es.svg",
    "pooling-http-waterfall-mobile.es.svg",
    "pooling-java-run.svg",
    "pooling-java-run.es.svg",
    "java-run.txt",
]

missing = [name for name in required if not (RESULTS / name).exists()]
assert not missing, f"missing evidence files: {missing}"

summary = json.loads((RESULTS / "evidence-summary.json").read_text(encoding="utf-8"))
assert len(summary["measurements"]) == 16, len(summary["measurements"])
assert len(summary["comparisons"]) == 8, len(summary["comparisons"])
for item in summary["comparisons"]:
    assert item["errors_direct"] == 0, item
    assert item["errors_pooled"] == 0, item
    assert item["direct_unique_connections"] > item["pooled_unique_connections"], item
    assert item["latency_speedup"] and item["latency_speedup"] > 1, item

terminal = (RESULTS / "pooling-terminal-output.svg").read_text(encoding="utf-8")
assert "python" in terminal and "node" in terminal and "exhaustion" in terminal

rows = [json.loads(line) for line in (RESULTS / "benchmark-results.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
pg_rows = {(row["client"], row["mode"]): row for row in rows if row["resource"] == "postgres" and row["client"] == "python"}
for mode in ["direct", "pooled"]:
    series = pg_rows[("python", mode)].get("server_connection_timeline") or []
    assert len(series) > 5, f"postgres {mode} timeline too short: {len(series)}"
assert pg_rows[("python", "pooled")]["server_peak_connections"] <= 13, pg_rows[("python", "pooled")]["server_peak_connections"]
assert pg_rows[("python", "direct")]["server_peak_connections"] >= 3, pg_rows[("python", "direct")]["server_peak_connections"]

exhaustion = json.loads((RESULTS / "python-exhaustion.json").read_text(encoding="utf-8"))
block_true = next(item for item in exhaustion if "pool_block=true" in item["scenario"])
block_false = next(item for item in exhaustion if "pool_block=false" in item["scenario"])
assert len(block_true["requests"]) == 6 and len(block_false["requests"]) == 6
assert block_true["wall_ms"] > block_false["wall_ms"] * 2, (block_true["wall_ms"], block_false["wall_ms"])
assert block_true["unique_connection_ids"] == 2 and block_false["unique_connection_ids"] == 6
for row in block_true["requests"] + block_false["requests"]:
    assert row["end_ms"] > row["start_ms"], row

java_output = (RESULTS / "java-run.txt").read_text(encoding="utf-8")
assert "distinct_backend_pids=4" in java_output, java_output
assert "http status: 200" in java_output
assert "waiting=4" in java_output or "waiting=3" in java_output or "waiting=2" in java_output, "no saturation snapshot shows queued threads"
print("evidence checks passed")
