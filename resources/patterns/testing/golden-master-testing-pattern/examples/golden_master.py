#!/usr/bin/env python3
"""Minimal hash-based golden-master harness for line-oriented CLI programs."""

import hashlib
import subprocess
import sys
from pathlib import Path


def run_target(command: list[str], input_line: str) -> str:
    completed = subprocess.run(
        command,
        input=input_line + "\n",
        text=True,
        capture_output=True,
        check=False,
    )
    if completed.returncode != 0:
        raise RuntimeError(f"target exited {completed.returncode}: {completed.stderr.strip()}")
    return completed.stdout


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def read_inputs(path: Path) -> list[str]:
    return [line.rstrip("\n") for line in path.read_text(encoding="utf-8").splitlines()]


def capture(command: list[str], inputs: list[str]) -> list[str]:
    return [f"{digest(run_target(command, line))}\t{line}" for line in inputs]


def verify(command: list[str], inputs: list[str], baseline_lines: list[str]) -> list[str]:
    expected = {line.split("\t", 1)[1]: line.split("\t", 1)[0] for line in baseline_lines}
    mismatches = []
    for line in inputs:
        actual = digest(run_target(command, line))
        if line not in expected:
            mismatches.append(f"{line}: missing from baseline")
        elif actual != expected[line]:
            mismatches.append(f"{line}: expected {expected[line]}, got {actual}")
    return mismatches


def main(argv: list[str]) -> int:
    if len(argv) < 5 or "--" not in argv:
        print("usage: golden_master.py capture|verify INPUTS BASELINE -- COMMAND [ARGS...]", file=sys.stderr)
        return 2

    mode, inputs_path, baseline_path = argv[1], Path(argv[2]), Path(argv[3])
    separator = argv.index("--")
    command = argv[separator + 1 :]
    inputs = read_inputs(inputs_path)

    if mode == "capture":
        baseline_path.write_text("\n".join(capture(command, inputs)) + "\n", encoding="utf-8")
        print(f"captured {len(inputs)} cases")
        return 0

    if mode == "verify":
        mismatches = verify(command, inputs, baseline_path.read_text(encoding="utf-8").splitlines())
        if mismatches:
            print("\n".join(mismatches[:10]), file=sys.stderr)
            return 1
        print(f"verified {len(inputs)} cases")
        return 0

    print(f"unknown mode: {mode}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
