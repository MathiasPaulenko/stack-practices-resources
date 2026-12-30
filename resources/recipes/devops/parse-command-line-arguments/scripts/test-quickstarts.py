#!/usr/bin/env python3
"""Smoke-test the quickstart files embedded verbatim in the recipe."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_CONVERT = "command=convert input=input.txt output=- count=2 uppercase=true verbose=false\n"
EXPECTED_VALIDATE = "command=validate input=input.txt strict=true\n"
EXPECTED_DASH = "command=convert input=--input.txt output=- count=1 uppercase=false verbose=false\n"
EXPECTED_USAGE_EXITS = {
    "python-argparse": 2,
    "node-commander": 1,
    "java-picocli": 2,
}


def java_classpath() -> str:
    separator = ";" if os.name == "nt" else ":"
    return separator.join(
        [str(ROOT / "target" / "classes"), str(ROOT / "target" / "dependency" / "picocli-4.7.6.jar")]
    )


def commands() -> dict[str, list[str]]:
    return {
        "python-argparse": [sys.executable, str(ROOT / "examples" / "quickstart_argparse.py")],
        "node-commander": ["node", str(ROOT / "examples" / "quickstart_commander.js")],
        "java-picocli": ["java", "-cp", java_classpath(), "FilexQuickstart"],
    }


def run(command: list[str], argv: list[str]) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        [*command, *argv],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )


def text(data: bytes) -> str:
    return data.decode("utf-8", errors="replace").replace("\r\n", "\n")


def check(condition: bool, message: str) -> None:
    if not condition:
        print(f"FAIL: {message}")
        raise SystemExit(1)


def main() -> int:
    for runtime, command in commands().items():
        happy = run(command, ["convert", "input.txt", "--count", "2", "--uppercase"])
        check(happy.returncode == 0, f"{runtime} quickstart happy exit")
        check(text(happy.stdout) == EXPECTED_CONVERT, f"{runtime} quickstart happy stdout")

        validate = run(command, ["validate", "input.txt", "--strict"])
        check(validate.returncode == 0, f"{runtime} quickstart validate exit")
        check(text(validate.stdout) == EXPECTED_VALIDATE, f"{runtime} quickstart validate stdout")

        dash = run(command, ["convert", "--", "--input.txt"])
        check(dash.returncode == 0, f"{runtime} quickstart double-dash exit")
        check(text(dash.stdout) == EXPECTED_DASH, f"{runtime} quickstart double-dash stdout")

        invalid = run(command, ["convert", "input.txt", "--count", "nope"])
        check(invalid.returncode == EXPECTED_USAGE_EXITS[runtime], f"{runtime} quickstart invalid exit")
        check(text(invalid.stdout) == "", f"{runtime} quickstart invalid stdout")
        check("usage:" in text(invalid.stderr).lower(), f"{runtime} quickstart invalid usage")
        check(b"[" not in invalid.stderr, f"{runtime} quickstart invalid stderr has ANSI")

        extra = run(command, ["convert", "input.txt", "extra"])
        check(extra.returncode == EXPECTED_USAGE_EXITS[runtime], f"{runtime} quickstart extra-operand exit")
        check(text(extra.stdout) == "", f"{runtime} quickstart extra-operand stdout")
        check("usage:" in text(extra.stderr).lower(), f"{runtime} quickstart extra-operand usage")
        check(b"[" not in extra.stderr, f"{runtime} quickstart extra-operand stderr has ANSI")

    print("PASS: 15 quickstart executions match the embedded examples")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
