"""Regenerate the opacity and failure-mode evidence for the Memento pattern."""

from __future__ import annotations

import json
import shlex
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUTPUTS = ROOT / "outputs"
JAVA_IMAGE = "eclipse-temurin:21-jdk"


def display_command(args: list[str]) -> str:
    return shlex.join(args)


def run_capture(
    name: str,
    args: list[str],
    *,
    expected_code: int = 0,
    shown_command: str | None = None,
) -> dict[str, object]:
    completed = subprocess.run(
        args,
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    command = shown_command or display_command(args)
    output = f"$ {command}\n{completed.stdout}"
    if completed.stderr:
        output += completed.stderr
    if completed.returncode != 0:
        output += f"[exit {completed.returncode}]\n"

    output_path = OUTPUTS / name
    output_path.write_text(output, encoding="utf-8")

    result: dict[str, object] = {
        "output": f"outputs/{name}",
        "command": command,
        "exit_code": completed.returncode,
        "expected_exit_code": expected_code,
    }
    if completed.returncode != expected_code:
        result["error"] = "unexpected exit code"
    return result


def command_output(args: list[str]) -> str:
    completed = subprocess.run(
        args,
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    return (completed.stdout or completed.stderr).strip().splitlines()[0]


def docker_java_command(script: str) -> list[str]:
    volume = f"{ROOT.as_posix()}:/work"
    return [
        "docker",
        "run",
        "--rm",
        "-v",
        volume,
        "-w",
        "/work",
        JAVA_IMAGE,
        "bash",
        "-lc",
        script,
    ]


def java_probe_commands() -> list[dict[str, object]]:
    def dockerize(script: str) -> list[str]:
        return docker_java_command(script)

    demo_script = (
        "mkdir -p /tmp/memento-classes && "
        "javac -d /tmp/memento-classes src/MementoDemo.java && "
        "java -cp /tmp/memento-classes MementoDemo"
    )
    peek_script = (
        "mkdir -p /tmp/memento-classes && "
        "javac -d /tmp/memento-classes src/MementoDemo.java probes/CaretakerPeeking.java"
    )
    test_script = (
        "mkdir -p /tmp/memento-classes && "
        "javac -d /tmp/memento-classes src/MementoDemo.java src/UndoRedoHistory.java "
        "tests/UndoRedoHistoryTest.java && "
        "java -cp /tmp/memento-classes UndoRedoHistoryTest"
    )

    return [
        run_capture(
            "java-demo.txt",
            dockerize(demo_script),
            shown_command=(
                "javac -d /tmp/memento-classes src/MementoDemo.java && "
                "java -cp /tmp/memento-classes MementoDemo"
            ),
        ),
        run_capture(
            "opacity-java.txt",
            dockerize(peek_script),
            expected_code=1,
            shown_command=(
                "javac -d /tmp/memento-classes src/MementoDemo.java "
                "probes/CaretakerPeeking.java"
            ),
        ),
        run_capture(
            "tests-java.txt",
            dockerize(test_script),
            shown_command=(
                "javac -d /tmp/memento-classes src/MementoDemo.java src/UndoRedoHistory.java "
                "tests/UndoRedoHistoryTest.java && java -cp /tmp/memento-classes UndoRedoHistoryTest"
            ),
        ),
    ]


def main() -> int:
    OUTPUTS.mkdir(exist_ok=True)
    results: dict[str, object] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "python": sys.version.split()[0],
        "node": command_output(["node", "--version"]),
        "java": command_output(["docker", "run", "--rm", JAVA_IMAGE, "java", "-version"]),
        "java_image": JAVA_IMAGE,
        "probes": [],
    }

    probes: list[dict[str, object]] = [
        run_capture(
            "opacity-python.txt",
            [sys.executable, "src/opacity_probe.py"],
            shown_command="python src/opacity_probe.py",
        ),
        run_capture("opacity-node.txt", ["node", "src/opacity_probe.js"]),
        run_capture(
            "opacity-typescript.txt",
            ["node", "--experimental-strip-types", "src/opacity_typescript.ts"],
        ),
        run_capture("failure-lab-node.txt", ["node", "src/failure_lab.js"]),
        run_capture(
            "typecheck-typescript.txt",
            ["node", "node_modules/typescript/bin/tsc", "--noEmit"],
            shown_command="npm run typecheck",
        ),
        run_capture(
            "typescript-extras-demo.txt",
            [
                "node",
                "--experimental-strip-types",
                "extras/memento_state_typescript_demo.mts",
            ],
        ),
        run_capture(
            "tests-typescript.txt",
            [
                "node",
                "--experimental-strip-types",
                "--test",
                "tests/memento_state_typescript.test.mts",
            ],
        ),
        run_capture(
            "tests-python.txt",
            [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", "test_*.py"],
            shown_command="python -m unittest discover -s tests -p 'test_*.py'",
        ),
        run_capture(
            "tests-node.txt",
            [
                "node",
                "--test",
                "tests/memento_pattern.test.js",
                "tests/undo_redo_history.test.js",
            ],
        ),
    ]
    probes.extend(java_probe_commands())

    results["probes"] = probes
    failures = [probe for probe in probes if "error" in probe]
    results["status"] = "failed" if failures else "passed"

    (OUTPUTS / "probe-summary.json").write_text(
        json.dumps(results, indent=2) + "\n",
        encoding="utf-8",
    )

    lines = ["# Memento probe summary", ""]
    for probe in probes:
        lines.append(
            f"- `{probe['output']}` — exit {probe['exit_code']} "
            f"(expected {probe['expected_exit_code']})"
        )
    lines.append("")
    lines.append(f"Status: {results['status']}")
    (OUTPUTS / "probe-summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    if failures:
        for probe in failures:
            print(f"failed: {probe['output']}", file=sys.stderr)
        return 1
    print(f"probe evidence written to {OUTPUTS}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
