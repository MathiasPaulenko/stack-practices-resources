"""Capture and verify full-output golden masters for the invoice report CLI."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

from oracle import outputs_match

ROOT = Path(__file__).parent
CORPUS_PATH = ROOT / "corpus.json"
BASELINE_PATH = ROOT / "golden_master.json"


def load_corpus(path: Path = CORPUS_PATH) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))["cases"]


def run_cli(command: list[str], input_data: dict, extra_env: dict[str, str] | None = None) -> str:
    env = os.environ.copy()
    if extra_env:
        env.update(extra_env)
    completed = subprocess.run(
        command,
        input=json.dumps(input_data, sort_keys=True),
        text=True,
        capture_output=True,
        env=env,
        cwd=ROOT,
        check=False,
    )
    if completed.returncode != 0:
        raise RuntimeError(f"command failed with exit {completed.returncode}: {completed.stderr.strip()}")
    return completed.stdout


def capture(command: list[str], corpus_path: Path, output_path: Path, env: dict[str, str]) -> dict:
    cases = []
    for case in load_corpus(corpus_path):
        output = run_cli(command, case["input"], env)
        cases.append(
            {
                "id": case["id"],
                "stratum": case["stratum"],
                "input": case["input"],
                "output": output,
                "sha256": hashlib.sha256(output.encode("utf-8")).hexdigest(),
            }
        )
    payload = {
        "methodology": {
            "measuredAt": "2026-12-29",
            "command": ["python" if item == sys.executable else item for item in command],
            "captureEnvironment": env,
            "caseCount": len(cases),
            "note": "Full stdout is stored so raw, scrubbed, and business oracles can all be evaluated.",
        },
        "cases": cases,
    }
    output_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return payload


def load_baseline(path: Path = BASELINE_PATH) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))["cases"]


def verify(command: list[str], baseline_path: Path, mode: str, env: dict[str, str]) -> tuple[int, list[str]]:
    mismatches = []
    for baseline_case in load_baseline(baseline_path):
        candidate = run_cli(command, baseline_case["input"], env)
        if not outputs_match(baseline_case["output"], candidate, mode):
            mismatches.append(baseline_case["id"])
    return len(mismatches), mismatches


def parse_env(values: list[str]) -> dict[str, str]:
    env = {}
    for value in values:
        key, separator, val = value.partition("=")
        if not separator:
            raise ValueError(f"environment override must use KEY=value: {value}")
        env[key] = val
    return env


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("capture", "verify"))
    parser.add_argument("--oracle", choices=("raw", "scrubbed", "business"), default="scrubbed")
    parser.add_argument("--corpus", type=Path, default=CORPUS_PATH)
    parser.add_argument("--baseline", type=Path, default=BASELINE_PATH)
    parser.add_argument("--env", action="append", default=[])
    parser.add_argument("--command", nargs="+", default=None)
    args = parser.parse_args()

    command = args.command
    if not command:
        command = [sys.executable, "refactored_report.py"]
    env = parse_env(args.env)

    if args.mode == "capture":
        payload = capture(command, args.corpus, args.baseline, env)
        print(f"captured {len(payload['cases'])} cases into {args.baseline.name}")
        return 0

    count, mismatches = verify(command, args.baseline, args.oracle, env)
    if count:
        print(f"{count} mismatches with oracle={args.oracle}: {', '.join(mismatches[:10])}")
        return 1
    print(f"golden master passed with oracle={args.oracle}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
