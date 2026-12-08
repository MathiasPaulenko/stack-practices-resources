import importlib.metadata
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
FIXTURES = [
    "fixtures/config.valid.yaml",
    "fixtures/config.valid.json",
    "fixtures/config.broken.yaml",
    "fixtures/probe.unknown.yaml",
    "fixtures/probe.semantic.yaml",
]


def run(name, command, cwd=ROOT):
    proc = subprocess.run(command, cwd=cwd, text=True, capture_output=True)
    transcript = proc.stdout + proc.stderr
    safe = name.replace("/", "-")
    (RESULTS / f"{safe}.txt").write_text(transcript, encoding="utf-8")
    match = re.search(r"^RESULT_JSON=(.+)$", proc.stdout, re.MULTILINE)
    payload = json.loads(match.group(1)) if match else {"validator": name, "status": "harness-error", "errors": []}
    payload["exitCode"] = proc.returncode
    payload["command"] = " ".join(command)
    return payload


def dependency_versions():
    lock_path = ROOT / "validators/node/package-lock.json"
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    packages = lock.get("packages", {})
    try:
        node_version = subprocess.check_output(["node", "--version"], text=True).strip().lstrip("v")
    except Exception:
        node_version = "unknown"
    return {
        "python": sys.version.split()[0],
        "pydantic": importlib.metadata.version("pydantic"),
        "pyyaml": importlib.metadata.version("PyYAML"),
        "node": node_version,
        "zod": packages.get("node_modules/zod", {}).get("version", "unknown"),
        "yamljs": packages.get("node_modules/yaml", {}).get("version", "unknown"),
        "javaImage": "maven:3.9.11-eclipse-temurin-17",
        "jackson": "2.18.2",
        "hibernateValidator": "8.0.1.Final",
        "goImage": "golang:1.25-alpine",
        "yamlv3": "3.0.1",
    }


def main():
    RESULTS.mkdir(exist_ok=True)
    runs = []
    for fixture in FIXTURES:
        for mode in ("lax", "strict"):
            runs.append(run(f"python-{mode}-{Path(fixture).name.replace('.' , '-')}", [sys.executable, "validators/python/validate_config.py", fixture, "--mode", mode]))
        runs.append(run(f"node-{Path(fixture).name.replace('.' , '-')}", ["node", "validators/node/validate_config.js", fixture]))

    root_windows = str(ROOT).replace("\\", "/")
    m2 = "parse-config-m2:/root/.m2"
    gomod = "parse-config-go-mod:/go/pkg/mod"
    for fixture in FIXTURES:
        fixture_in_container = "../../" + fixture
        java_cmd = [
            "docker", "run", "--rm", "-v", f"{root_windows}:/work", "-v", m2,
            "-w", "/work/validators/java", "maven:3.9.11-eclipse-temurin-17",
            "mvn", "-q", "compile", "exec:java", "-Dexec.mainClass=com.stackpractices.config.ConfigValidator", f"-Dexec.args={fixture_in_container}",
        ]
        runs.append(run(f"java-{Path(fixture).name.replace('.' , '-')}", java_cmd))
        go_cmd = [
            "docker", "run", "--rm", "-v", f"{root_windows}:/work", "-v", gomod,
            "-w", "/work/validators/go", "golang:1.25-alpine", "sh", "-c", f"go build -o /tmp/validate validate_config.go && /tmp/validate {fixture_in_container}",
        ]
        runs.append(run(f"go-{Path(fixture).name.replace('.' , '-')}", go_cmd))

    manifest = {
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "versions": dependency_versions(),
        "runs": runs,
    }
    (RESULTS / "runs.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    failures = [item for item in runs if item["status"] == "harness-error"]
    print(f"runs={len(runs)} harness_errors={len(failures)}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
