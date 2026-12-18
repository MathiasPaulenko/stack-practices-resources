"""Regression checks for the generated TOML parsing evidence."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"

required = [
    "runs.json",
    "matrix.json",
    "toml-runtime-matrix.svg",
    "toml-runtime-matrix.es.svg",
    "toml-runtime-matrix-mobile.svg",
    "toml-runtime-matrix-mobile.es.svg",
    "roundtrip-python-tomliw.toml",
    "roundtrip-python-tomlkit.toml",
    "roundtrip-node-smol-toml.toml",
    "roundtrip-java-jackson.toml",
]
missing = [name for name in required if not (RESULTS / name).exists()]
assert not missing, f"missing evidence files: {missing}"

manifest = json.loads((RESULTS / "runs.json").read_text(encoding="utf-8"))
runs = {item["name"]: item for item in manifest["runs"]}
assert len(manifest["runs"]) == 40, len(manifest["runs"])
assert all(item.get("exitCode") == 0 for item in manifest["runs"])
assert "generatedAt" not in manifest

for prefix in ("python", "node", "java"):
    ownership = runs[f"{prefix}-parse-ownership-trap"]["ownership"]
    assert ownership["featuresPath"] == "database.server.features"
    assert ownership["datesPath"] == "servers.1"
    assert "started" in ownership["serverKeys"]

assert runs["python-parse-multi-error"]["errorCount"] == 1
assert runs["node-parse-multi-error"]["errorCount"] == 1
assert runs["java-parse-multi-error"]["errorCount"] == 2
assert runs["python-parse-big-int"]["integer"]["status"] == "exact"
assert runs["node-parse-big-int"]["integer"]["status"] == "rejected"
assert runs["java-parse-big-int"]["integer"]["status"] == "exact"
assert runs["python-roundtrip-tomliw"]["commentsPreserved"] is False
assert runs["python-roundtrip-tomlkit"]["commentsPreserved"] is True
assert runs["node-roundtrip-smol-toml"]["commentsPreserved"] is False
assert runs["java-roundtrip-jackson"]["commentsPreserved"] is False

matrix = json.loads((RESULTS / "matrix.json").read_text(encoding="utf-8"))
assert matrix["javascript-smol-toml"]["bigint"] == "rejected"
assert matrix["python-tomlkit"]["comments"] == "yes"
assert matrix["java-tomlj-jackson"]["accumulate"] == "2"

for name, width, height in [
    ("toml-runtime-matrix.svg", 900, 360),
    ("toml-runtime-matrix.es.svg", 900, 360),
    ("toml-runtime-matrix-mobile.svg", 360, 500),
    ("toml-runtime-matrix-mobile.es.svg", 360, 500),
]:
    text = (RESULTS / name).read_text(encoding="utf-8")
    assert f'width="{width}" height="{height}"' in text, name
    assert re.search(r'<svg[^>]+viewBox="', text), name

print("evidence checks passed")
