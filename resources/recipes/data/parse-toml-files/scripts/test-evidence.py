"""Regression checks for the generated TOML parsing evidence."""
import datetime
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
assert len(manifest["runs"]) == 52, len(manifest["runs"])
assert all(item.get("exitCode") == 0 for item in manifest["runs"])
assert "generatedAt" not in manifest

measured = manifest["methodology"].get("measuredAt")
assert measured, "methodology.measuredAt is missing"
datetime.date.fromisoformat(measured)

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

for prefix in ("python", "node", "java", "python-tomlkit"):
    dotted = runs[f"{prefix}-parse-dotted-keys"]["dotted"]
    assert dotted["replicaHostPath"] == "database.replica.host"
    assert dotted["tlsEnabledPath"] == "server.tls.enabled"
    literal_run = runs[f"{prefix}-parse-literal-strings"]
    assert literal_run["status"] == "ok"
    literal = literal_run["literalStrings"]
    assert literal["literalPath"] == literal["escapedPath"] == r"C:\ops\config"
    assert literal["multilineLines"] == 2

for prefix in ("python", "node", "python-tomlkit"):
    inline = runs[f"{prefix}-parse-inline-table-v1-1"]
    assert inline["status"] == "ok"
    assert inline["inlineTable"]["tlsEnabled"] is True
    assert inline["inlineTable"]["alpnCount"] == 2

java_inline = runs["java-parse-inline-table-v1-1"]
assert java_inline["tomljSyntax"] == "accepted"
assert java_inline["status"] == "parse-error"
assert java_inline["failureLayer"] == "jackson-databind"
assert java_inline["errors"][0]["line"] == 2
assert java_inline["errors"][0]["column"] == 8

assert runs["python-parse-proto"]["proto"]["status"] == "accepted"
assert runs["node-parse-proto"]["proto"]["ownProperty"] is True
assert runs["java-parse-proto"]["proto"]["status"] == "accepted"
assert runs["python-tomlkit-parse-proto"]["proto"]["value"] == "polluted"

# Cross-check runs.json against the raw transcripts. A hand edit in either
# artifact must break this test.
METADATA_KEYS = {"name", "exitCode", "command", "transcript", "kind"}
for item in manifest["runs"]:
    raw = (RESULTS / item["transcript"]).read_text(encoding="utf-8")
    match = re.search(r"^RESULT_JSON=(.+)$", raw, re.MULTILINE)
    if match:
        payload = json.loads(match.group(1))
        derived = {key: value for key, value in item.items() if key not in METADATA_KEYS}
        assert derived == payload, f"{item['name']}: runs.json drifted from its transcript"
    else:
        assert item.get("output") == raw.strip(), f"{item['name']}: example transcript drifted"


def transcript(name):
    return (RESULTS / f"{name}.txt").read_text(encoding="utf-8")


# The duplicate-key fixture quoted in the recipe is byte-locked: the page cites
# error positions for exactly this content.
fixture = (ROOT / "fixtures/duplicate-key.toml").read_text(encoding="utf-8")
expected_fixture = "[database]\n" + 'host = "localhost"\n' + "port = 5432\n" + "port = 5433\n"
assert fixture == expected_fixture
assert "Cannot overwrite a value (at line 4, column 12)" in transcript("python-parse-duplicate-key")
node_dup = transcript("node-parse-duplicate-key")
assert "trying to redefine an already defined table or value" in node_dup
assert '"line":4,"column":1' in node_dup
assert "port previously defined at line 3, column 1 (line 4, column 1)" in transcript("java-parse-duplicate-key")

# The smol-toml rejection transcript carries the range error that justifies
# the "rejected" status derived in runs.json.
node_bigint = transcript("node-parse-big-int")
assert "integer value cannot be represented losslessly" in node_bigint
assert runs["node-parse-big-int"]["integer"]["reason"] == "Invalid TOML document: integer value cannot be represented losslessly"

# Ownership transcripts serialize the exact paths the derived fields claim.
for prefix in ("python", "node", "java"):
    raw = transcript(f"{prefix}-parse-ownership-trap")
    assert "database.server.features" in raw, prefix
    assert "servers.1" in raw, prefix

# The Java multi-error transcript carries both messages behind errorCount 2.
# Inside RESULT_JSON the messages are JSON-escaped, so pins compare in that form.
java_multi = transcript("java-parse-multi-error")
first_message = 'Unexpected end of line, expected " or a character (line 4, column 22)'
assert json.dumps(first_message)[1:-1] in java_multi
assert "port previously defined at line 2, column 1 (line 3, column 1)" in java_multi

# The tomlkit round-trip transcript shows the preserved comment inline.
assert "# development port" in transcript("python-roundtrip-tomlkit")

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
