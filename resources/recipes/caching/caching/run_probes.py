import csv
import json
import os
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
EVIDENCE = ROOT / "evidence"
BUILD = ROOT / "build"


def mvn_command(*args):
    wrapper = ROOT / ("mvnw.cmd" if os.name == "nt" else "mvnw")
    return [str(wrapper), *args]


def execute(command):
    return subprocess.run(
        command,
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )


def write_transcript(name, completed):
    transcript = completed.stdout
    if completed.stderr:
        transcript += "\n[stderr]\n" + completed.stderr
    (EVIDENCE / f"{name}-output.txt").write_text(transcript, encoding="utf-8")
    return completed.returncode


def run_command(name, command):
    returncode = write_transcript(name, execute(command))
    if returncode != 0:
        raise RuntimeError(f"{name} probe failed with exit code {returncode}; see evidence/{name}-output.txt")


def run_java_example():
    classpath_file = BUILD / "classpath.txt"
    dependency_copy = execute(mvn_command("-q", "dependency:build-classpath", "-Dmdep.outputFile=build/classpath.txt"))
    if dependency_copy.returncode != 0 or not classpath_file.exists():
        raise RuntimeError("could not build the Java example classpath")
    classpath = classpath_file.read_text(encoding="utf-8").strip()
    classes = BUILD / "example-classes"
    compile_command = [
        "javac",
        "-cp",
        classpath,
        "-d",
        str(classes),
        str(ROOT / "examples" / "BoundedMemoization.java"),
        str(ROOT / "examples" / "BoundedMemoizationContractTest.java"),
    ]
    compiled = execute(compile_command)
    transcript = compiled.stdout
    if compiled.stderr:
        transcript += "\n[compile stderr]\n" + compiled.stderr
    if compiled.returncode == 0:
        for class_name in ("BoundedMemoization", "BoundedMemoizationContractTest"):
            run = execute(["java", "-cp", str(classes) + os.pathsep + classpath, class_name])
            transcript += run.stdout
            if run.stderr:
                transcript += f"\n[{class_name} stderr]\n" + run.stderr
            if run.returncode != 0:
                returncode = run.returncode
                break
        else:
            returncode = 0
    else:
        returncode = compiled.returncode
    (EVIDENCE / "java-example-output.txt").write_text(transcript, encoding="utf-8")
    if returncode != 0:
        raise RuntimeError("java example failed; see evidence/java-example-output.txt")


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def main():
    EVIDENCE.mkdir(exist_ok=True)
    BUILD.mkdir(exist_ok=True)

    run_command("python", [sys.executable, "python_probes.py"])
    run_command("node", ["node", "node_probes.mjs"])
    run_command("java", mvn_command("-q", "compile", "exec:java"))
    run_command("python-example", [sys.executable, "examples/python_memoize_bounded.py"])
    run_command("node-example", ["node", "examples/js_memoize_bounded.mjs"])
    run_java_example()

    payloads = {
        "python": load_json(BUILD / "python-results.json"),
        "node": load_json(BUILD / "node-results.json"),
        "java": load_json(BUILD / "java-results.json"),
    }

    runtime_methodology = {
        "python": {
            "runtime": payloads["python"]["version"],
            "cachetools": payloads["python"]["libraries"]["cachetools"],
        },
        "node": {
            "runtime": payloads["node"]["version"],
            "lruCache": payloads["node"]["libraries"]["lruCache"],
        },
        "java": {
            "runtime": payloads["java"]["version"],
            "caffeine": payloads["java"]["libraries"]["caffeine"],
        },
    }

    results_path = EVIDENCE / "results.json"
    measured_at = date.today().isoformat()
    if results_path.exists():
        previous_methodology = load_json(results_path)["methodology"]
        same_environment = all(
            previous_methodology.get(runtime) == runtime_methodology[runtime]
            for runtime in ("python", "node", "java")
        )
        if same_environment:
            measured_at = previous_methodology["measuredAt"]

    probes = []
    for runtime in ("python", "node", "java"):
        probes.extend(payloads[runtime]["probes"])

    data = {
        "methodology": {
            "measuredAt": measured_at,
            **runtime_methodology,
        },
        "probes": probes,
    }
    results_path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    with (EVIDENCE / "results.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["id", "runtime", "probe", "expected", "observed", "pass"])
        writer.writeheader()
        for probe in probes:
            writer.writerow({key: probe[key] for key in writer.fieldnames})

    failed = [probe["id"] for probe in probes if not probe["pass"]]
    print(f"probes={len(probes)} failed={len(failed)} measuredAt={measured_at}")
    if failed:
        print("failed probes: " + ", ".join(failed))
        raise SystemExit(1)


if __name__ == "__main__":
    main()
