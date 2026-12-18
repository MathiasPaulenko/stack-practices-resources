import importlib.metadata
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
FIXTURES = [
    "fixtures/valid.toml",
    "fixtures/ownership-trap.toml",
    "fixtures/duplicate-key.toml",
    "fixtures/unterminated.toml",
    "fixtures/multi-error.toml",
    "fixtures/types.toml",
    "fixtures/big-int.toml",
    "fixtures/proto.toml",
]
MEASURED_ON = "2026-12-18"


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def run(name, command, cwd=ROOT):
    proc = subprocess.run(command, cwd=cwd, text=True, capture_output=True)
    transcript = proc.stdout + proc.stderr
    transcript_name = slug(name) + ".txt"
    (RESULTS / transcript_name).write_text(transcript, encoding="utf-8")
    match = re.search(r"^RESULT_JSON=(.+)$", proc.stdout, re.MULTILINE)
    if match:
        payload = json.loads(match.group(1))
    else:
        payload = {"status": "ok" if proc.returncode == 0 else "failed", "output": transcript.strip()}
    payload["name"] = name
    payload["exitCode"] = proc.returncode
    payload["command"] = " ".join(command)
    payload["transcript"] = transcript_name
    return payload


def maven_base():
    maven = os.environ.get("MAVEN_CMD")
    if maven:
        return shlex.split(maven)
    resolved = shutil.which("mvn")
    if not resolved:
        return ["mvn"]
    name = Path(resolved).resolve().name
    return ["mvn.cmd" if name.lower() == "mvn.cmd" else name]


def maven_command(args):
    return maven_base() + [
        "-q",
        "compile",
        "exec:java",
        "-Dexec.mainClass=TomlLab",
        "-Dexec.args=" + args,
    ]


def node_package_version(package):
    lock = json.loads((ROOT / "package-lock.json").read_text(encoding="utf-8"))
    return lock.get("packages", {}).get(f"node_modules/{package}", {}).get("version", "unknown")


def versions():
    try:
        node_version = subprocess.check_output(["node", "--version"], text=True).strip().lstrip("v")
    except Exception:
        node_version = "unknown"
    return {
        "python": sys.version.split()[0],
        "tomliW": importlib.metadata.version("tomli-w"),
        "tomlkit": importlib.metadata.version("tomlkit"),
        "node": node_version,
        "smolToml": node_package_version("smol-toml"),
        "java": "21",
        "maven": "3.9.11",
        "tomlj": "2.2.0",
        "jacksonDataformatToml": "2.22.4",
    }


def main():
    RESULTS.mkdir(exist_ok=True)
    runs = []

    examples = [
        ("example-python-read-write", [sys.executable, "examples/python_read_write.py"]),
        ("example-python-edit-comments", [sys.executable, "examples/python_edit_comments.py"]),
        ("example-node-read-write", ["node", "examples/node_read_write.mjs"]),
    ]
    for name, command in examples:
        item = run(name, command)
        item["kind"] = "copyable-example"
        runs.append(item)

    java_example = maven_base() + [
        "-q", "compile", "exec:java", "-Dexec.mainClass=TomlQuickstart"
    ]
    item = run("example-java-quickstart", java_example)
    item["kind"] = "copyable-example"
    runs.append(item)

    for fixture in FIXTURES:
        for prefix, command in [
            ("python", [sys.executable, "runners/python_lab.py", "parse", fixture]),
            ("node", ["node", "runners/node_lab.mjs", "parse", fixture]),
            ("java", maven_command(f"parse {fixture}")),
        ]:
            fixture_name = Path(fixture).stem
            item = run(f"{prefix}-parse-{fixture_name}", command)
            item["kind"] = "parse-fixture"
            runs.append(item)

    for fixture in FIXTURES:
        fixture_name = Path(fixture).stem
        item = run(f"python-tomlkit-parse-{fixture_name}", [sys.executable, "runners/python_lab.py", "parse-tomlkit", fixture])
        item["kind"] = "parse-fixture"
        runs.append(item)

    roundtrips = [
        ("python-roundtrip-tomliw", [sys.executable, "runners/python_lab.py", "roundtrip-tomliw"]),
        ("python-roundtrip-tomlkit", [sys.executable, "runners/python_lab.py", "roundtrip-tomlkit"]),
        ("node-roundtrip-smol-toml", ["node", "runners/node_lab.mjs", "roundtrip"]),
        ("java-roundtrip-jackson", maven_command("roundtrip")),
    ]
    for name, command in roundtrips:
        item = run(name, command)
        item["kind"] = "roundtrip"
        runs.append(item)

    manifest = {
        "methodology": {
            "measuredOn": MEASURED_ON,
            "corpus": "Shared TOML fixtures parsed by Python, JavaScript, and Java runners; outputs are raw transcripts, not edited excerpts.",
            "javaExecution": "Local Maven command resolved from MAVEN_CMD or PATH.",
        },
        "versions": versions(),
        "runs": runs,
    }
    (RESULTS / "runs.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    failures = [item["name"] for item in runs if item.get("exitCode") != 0 or item.get("status") == "failed"]
    print(f"runs={len(runs)} failures={len(failures)}")
    if failures:
        print("failed=" + ",".join(failures))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
