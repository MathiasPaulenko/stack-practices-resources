"""Run and verify every interpreter-pattern example, then save failure-matrix evidence.

Run: python verify.py
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUTPUT_DIR = ROOT / "outputs"
OUTPUT_FILE = OUTPUT_DIR / "failure-matrix.txt"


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

    with tempfile.TemporaryDirectory() as temp_dir:
        require_success(["javac", "-d", temp_dir, "InterpreterPattern.java"])
        expect_output(
            "java arithmetic example",
            require_success(["java", "-cp", temp_dir, "InterpreterPattern"]),
            ["8.0"],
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
    environment = [
        f"python: {first_line([sys.executable, '--version'])}",
        f"node: {first_line(['node', '--version'])}",
        f"javac: {first_line(['javac', '-version'])}",
        f"tsx: {tsx_version[0] if tsx_version else 'resolved by npx'}",
    ]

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
