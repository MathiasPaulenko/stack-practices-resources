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
print("evidence checks passed")
