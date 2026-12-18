import importlib.metadata
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import date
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
    "fixtures/dotted-keys.toml",
    "fixtures/literal-strings.toml",
    "fixtures/inline-table-v1-1.toml",
]


def measured_at():
    # Date of the original measurement, written once and carried over verbatim
    # on re-runs so the evidence stays byte-stable. Deleting results/ starts a
    # new measurement and stamps a new date.
    path = RESULTS / "runs.json"
    if path.exists():
        try:
            prior = json.loads(path.read_text(encoding="utf-8")).get("methodology", {})
        except json.JSONDecodeError:
            prior = {}
        for key in ("measuredAt", "measuredOn"):
            if prior.get(key):
                return prior[key]
    return date.today().isoformat()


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


def command_output(command):
    try:
        return subprocess.check_output(command, stderr=subprocess.STDOUT, text=True, timeout=20)
    except Exception:
        return ""


def java_major_version():
    match = re.search(r'version "([^"]+)"', command_output(["java", "-version"]))
    if not match:
        return "unknown"
    parts = match.group(1).split(".")
    return parts[1] if parts[0] == "1" and len(parts) > 1 else parts[0]


def maven_version():
    match = re.search(r"Apache Maven ([^\s]+)", command_output(maven_base() + ["--version"]))
    return match.group(1) if match else "unknown"


def pom_dependency_version(artifact_id):
    namespace = {"m": "http://maven.apache.org/POM/4.0.0"}
    root = ET.parse(ROOT / "pom.xml").getroot()
    for dependency in root.findall(".//m:dependency", namespace):
        artifact = dependency.find("m:artifactId", namespace)
        version = dependency.find("m:version", namespace)
        if artifact is not None and artifact.text == artifact_id and version is not None:
            return version.text
    return "unknown"


def versions():
    node_version = command_output(["node", "--version"]).strip().lstrip("v") or "unknown"
    return {
        "python": sys.version.split()[0],
        "tomliW": importlib.metadata.version("tomli-w"),
        "tomlkit": importlib.metadata.version("tomlkit"),
        "node": node_version,
        "smolToml": node_package_version("smol-toml"),
        "java": java_major_version(),
        "maven": maven_version(),
        "tomlj": pom_dependency_version("tomlj"),
        "jacksonDataformatToml": pom_dependency_version("jackson-dataformat-toml"),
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
            "measuredAt": measured_at(),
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
