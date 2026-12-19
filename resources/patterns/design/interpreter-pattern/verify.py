"""Run and verify every interpreter-pattern example, then save failure-matrix evidence.

Run: python verify.py
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUTPUT_DIR = ROOT / "outputs"
OUTPUT_FILE = OUTPUT_DIR / "failure-matrix.txt"
LADDER_FILE = OUTPUT_DIR / "recursion-depth-ladder.json"
PROBE_DEPTHS = [100, 500, 1000, 2000, 4000, 8000, 16000, 32000]


def run(command: list[str] | str, *, shell: bool = False, cwd: Path = ROOT) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        cwd=cwd,
        shell=shell,
        text=True,
        capture_output=True,
        check=False,
    )


def require_success(command: list[str] | str, *, shell: bool = False, cwd: Path = ROOT) -> subprocess.CompletedProcess[str]:
    result = run(command, shell=shell, cwd=cwd)
    if result.returncode != 0:
        rendered = command if isinstance(command, str) else " ".join(command)
        raise RuntimeError(f"command failed: {rendered}\n{result.stdout}{result.stderr}")
    return result


def output_lines(result: subprocess.CompletedProcess[str]) -> list[str]:
    return result.stdout.strip().splitlines()


def expect_output(label: str, result: subprocess.CompletedProcess[str], expected: list[str]) -> None:
    actual = output_lines(result)
    if actual != expected:
        raise RuntimeError(f"{label} output drifted\nexpected: {expected!r}\nactual:   {actual!r}")
    print(f"ok {label}")


def first_line(command: list[str]) -> str:
    result = run(command)
    text = (result.stdout or result.stderr).strip()
    return text.splitlines()[0] if text else "unavailable"


def parse_depth_ladder(lines: list[str], language: str) -> list[dict[str, int | str]]:
    prefix = f"{language} recursion-depth-ladder: "
    matches = [line[len(prefix):] for line in lines if line.startswith(prefix)]
    if len(matches) != 1:
        raise RuntimeError(f"{language} recursion ladder missing or duplicated")

    entries = []
    for item in matches[0].split(","):
        depth_text, outcome = item.split("=", 1)
        entries.append({
            "depth": int(depth_text),
            "outcome": "success" if outcome == "ok" else "failure",
        })
    if [entry["depth"] for entry in entries] != PROBE_DEPTHS:
        raise RuntimeError(f"{language} recursion ladder depths changed unexpectedly")
    return entries


def parse_first_failure(lines: list[str], language: str) -> tuple[int, str]:
    prefix = f"{language} recursion-first-failing-probe: depth "
    matches = [line[len(prefix):] for line in lines if line.startswith(prefix)]
    if len(matches) != 1:
        raise RuntimeError(f"{language} first-failure line missing or duplicated")
    depth_text, error_text = matches[0].split(" (", 1)
    return int(depth_text), error_text.removesuffix(")")


def ladder_runtime(lines: list[str], language: str, label: str) -> dict[str, object]:
    depths = parse_depth_ladder(lines, language)
    first_failure, error_type = parse_first_failure(lines, language)
    observed_first_failure = next((entry["depth"] for entry in depths if entry["outcome"] == "failure"), None)
    if observed_first_failure != first_failure:
        raise RuntimeError(f"{language} ladder and first-failure lines disagree")
    return {
        "id": language,
        "label": label,
        "errorType": error_type,
        "firstFailure": first_failure,
        "depths": depths,
    }


def without_measurement_date(payload: dict[str, object]) -> dict[str, object]:
    comparable = json.loads(json.dumps(payload))
    comparable.get("methodology", {}).pop("measuredAt", None)
    return comparable


def write_ladder_json(payload: dict[str, object]) -> None:
    measured_at = date.today().isoformat()
    if LADDER_FILE.exists():
        existing = json.loads(LADDER_FILE.read_text(encoding="utf-8"))
        if without_measurement_date(existing) == without_measurement_date(payload):
            measured_at = existing.get("methodology", {}).get("measuredAt", measured_at)
    payload["methodology"]["measuredAt"] = measured_at
    LADDER_FILE.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> None:
    OUTPUT_DIR.mkdir(exist_ok=True)

    expect_output(
        "python arithmetic example",
        require_success([sys.executable, "interpreter_pattern.py"]),
        ["8"],
    )
    expect_output(
        "javascript arithmetic example",
        require_success(["node", "interpreter-pattern.js"]),
        ["8"],
    )

    expect_output(
        "python verbatim missing-variable default",
        require_success([
            sys.executable,
            "-c",
            "import interpreter_pattern; print(interpreter_pattern.Variable('missing').interpret({}))",
        ]),
        ["0"],
    )
    javascript_probe = (
        "const fs=require('fs');"
        "const vm=require('vm');"
        "const logs=[];"
        "const sandbox={console:{log:(value)=>logs.push(String(value))}};"
        "vm.runInNewContext(fs.readFileSync('interpreter-pattern.js','utf8'),sandbox);"
        "vm.runInNewContext('console.log(new Variable(\"missing\").interpret({}))',sandbox);"
        "console.log(logs[logs.length-1]);"
    )
    expect_output(
        "javascript verbatim missing-variable default",
        require_success(["node", "-e", javascript_probe]),
        ["0"],
    )

    with tempfile.TemporaryDirectory() as temp_dir:
        require_success(["javac", "-d", temp_dir, "InterpreterPattern.java"])
        expect_output(
            "java arithmetic example",
            require_success(["java", "-cp", temp_dir, "InterpreterPattern"]),
            ["8.0"],
        )
        probe_source = Path(temp_dir) / "MissingVariableProbe.java"
        probe_source.write_text(
            """import java.util.Map;

public class MissingVariableProbe {
    public static void main(String[] args) {
        System.out.println(new InterpreterPattern.Variable(\"missing\").interpret(Map.of()));
    }
}
""",
            encoding="utf-8",
        )
        require_success(["javac", "-cp", temp_dir, "-d", temp_dir, str(probe_source)])
        expect_output(
            "java verbatim missing-variable default",
            require_success(["java", "-cp", temp_dir, "MissingVariableProbe"]),
            ["0.0"],
        )

    expect_output(
        "typescript config dsl",
        require_success("npx tsx config-dsl.ts", shell=True),
        [
            "OK: name = Alice",
            "OK: role = admin",
            "Alice",
            "OK: role deleted",
        ],
    )

    python_matrix = require_success([sys.executable, "failure_matrix.py"])
    print("ok python failure matrix")
    node_matrix = require_success(["node", "failure-matrix.js"])
    print("ok javascript failure matrix")

    with tempfile.TemporaryDirectory() as temp_dir:
        require_success(["javac", "-d", temp_dir, "FailureMatrix.java"])
        java_matrix = require_success(["java", "-cp", temp_dir, "FailureMatrix"])
        print("ok java failure matrix")

        broken_compile = run(["javac", "-d", temp_dir, "TypeMismatchBroken.java"])
        if broken_compile.returncode == 0:
            raise RuntimeError("TypeMismatchBroken.java compiled unexpectedly")
        broken_output = (broken_compile.stdout + broken_compile.stderr).strip().splitlines()
        if not any("incompatible types" in line for line in broken_output):
            raise RuntimeError("javac type-mismatch diagnostic changed unexpectedly")
        print("ok java type-mismatch diagnostic")

    npx_tsx_version = run("npx tsx --version", shell=True)
    tsx_version = (npx_tsx_version.stdout or npx_tsx_version.stderr).strip().splitlines()
    versions = {
        "python": first_line([sys.executable, "--version"]),
        "node": first_line(["node", "--version"]),
        "javac": first_line(["javac", "-version"]),
    }
    environment = [
        f"python: {versions['python']}",
        f"node: {versions['node']}",
        f"javac: {versions['javac']}",
        f"tsx: {tsx_version[0] if tsx_version else 'resolved by npx'}",
    ]

    ladder_payload = {
        "schemaVersion": 1,
        "methodology": {
            "measuredAt": "",
            "probe": "left-leaning tree of nested Add nodes; every depth is evaluated independently",
            "depths": PROBE_DEPTHS,
            "interpretation": "robustness probe, not a portable stack limit or speed comparison",
        },
        "environment": versions,
        "runtimes": [
            ladder_runtime(output_lines(python_matrix), "python", "Python"),
            ladder_runtime(output_lines(node_matrix), "javascript", "JavaScript"),
            ladder_runtime(output_lines(java_matrix), "java", "Java"),
        ],
    }
    write_ladder_json(ladder_payload)
    print("ok recursion depth dataset")

    sections = [
        "Interpreter pattern failure-matrix evidence",
        "",
        "Environment",
        *(f"- {line}" for line in environment),
        "",
        "$ python failure_matrix.py",
        *output_lines(python_matrix),
        "",
        "$ node failure-matrix.js",
        *output_lines(node_matrix),
        "",
        "$ javac FailureMatrix.java && java FailureMatrix",
        *output_lines(java_matrix),
        "",
        "$ javac TypeMismatchBroken.java",
        *broken_output,
        "",
    ]
    OUTPUT_FILE.write_text("\n".join(sections), encoding="utf-8")
    print(f"wrote {OUTPUT_FILE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
