#!/usr/bin/env python3
"""Oracle checks for the CLI parsing evidence cited by the recipe."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"

EXPECTED_RUNTIMES = {"python-argparse", "node-commander", "java-picocli"}
EXPECTED_BEHAVIOR_CASES = {
    "happy_convert",
    "stdin_stdout",
    "validate_ok",
    "strict_reject",
    "invalid_count",
    "zero_count",
    "unknown_option",
    "missing_input",
    "extra_operand",
    "double_dash",
    "missing_file",
    "root_help",
    "convert_help",
    "version",
}
EXPECTED_CONFIG_CASES = {
    "config_default",
    "config_file",
    "config_env",
    "config_cli",
}
EXPECTED_CASES = EXPECTED_BEHAVIOR_CASES | EXPECTED_CONFIG_CASES
EXPECTED_CONFIG_STDOUT = {
    "config_default": "output=- source=default\n",
    "config_file": "output=build/report.txt source=config\n",
    "config_env": "output=env-output.txt source=env\n",
    "config_cli": "output=cli-output.txt source=cli\n",
}
CONFIG_SVGS = [
    "config-precedence.svg",
    "config-precedence.es.svg",
    "config-precedence-mobile.svg",
    "config-precedence-mobile.es.svg",
]
USAGE_ERROR_CASES = ["invalid_count", "zero_count", "unknown_option", "missing_input", "extra_operand"]
EXPECTED_USAGE_EXITS = {
    "python-argparse": 2,
    "node-commander": 1,
    "java-picocli": 2,
}


def fail(message: str) -> None:
    print(f"FAIL: {message}")
    raise SystemExit(1)


def assert_equal(actual, expected, message: str) -> None:
    if actual != expected:
        fail(f"{message}: expected {expected!r}, got {actual!r}")


def assert_true(value: bool, message: str) -> None:
    if not value:
        fail(message)


def main() -> int:
    runs_path = RESULTS / "runs.json"
    matrix_path = RESULTS / "matrix.json"
    if not runs_path.exists() or not matrix_path.exists():
        fail("run scripts/run_experiment.py and scripts/build_matrix.py first")

    payload = json.loads(runs_path.read_text(encoding="utf-8"))
    matrix = json.loads(matrix_path.read_text(encoding="utf-8"))
    runs = payload["runs"]
    by_key = {(run["runtime"], run["case"]): run for run in runs}

    assert_equal({run["runtime"] for run in runs}, EXPECTED_RUNTIMES, "runtime set")
    assert_equal({run["case"] for run in runs}, EXPECTED_CASES, "case set")
    assert_equal(len(runs), len(EXPECTED_RUNTIMES) * len(EXPECTED_CASES), "run count")

    for runtime in sorted(EXPECTED_RUNTIMES):
        def get(case: str) -> dict:
            return by_key[(runtime, case)]

        assert_equal(get("happy_convert")["exitCode"], 0, f"{runtime} happy exit")
        assert_equal(
            get("happy_convert")["stdout"],
            "ALPHA\nBETA\nALPHA\nBETA\n",
            f"{runtime} happy stdout",
        )
        assert_true(
            "read=fixtures/sample.txt write=- bytes=22" in get("happy_convert")["stderr"],
            f"{runtime} verbose diagnostics missing or wrong",
        )

        assert_equal(get("stdin_stdout")["exitCode"], 0, f"{runtime} stdin/stdout exit")
        assert_equal(get("stdin_stdout")["stdout"], "STDIN PAYLOAD\n", f"{runtime} stdin/stdout output")
        assert_equal(get("validate_ok")["stdout"], "valid=true lines=2\n", f"{runtime} validate output")

        assert_equal(get("strict_reject")["exitCode"], 3, f"{runtime} strict business-rule exit")
        assert_equal(get("strict_reject")["stdout"], "", f"{runtime} strict stdout")
        assert_true("trailing whitespace" in get("strict_reject")["stderr"], f"{runtime} strict diagnostic")

        assert_equal(get("missing_file")["exitCode"], 3, f"{runtime} missing-file exit")
        assert_equal(get("missing_file")["stdout"], "", f"{runtime} missing-file stdout")

        for case in USAGE_ERROR_CASES:
            assert_equal(
                get(case)["exitCode"],
                EXPECTED_USAGE_EXITS[runtime],
                f"{runtime} {case} usage exit",
            )
            assert_equal(get(case)["stdout"], "", f"{runtime} {case} parse-error stdout")
            assert_true("usage:" in get(case)["stderr"].lower(), f"{runtime} {case} does not show usage")

        assert_true("nope" in get("invalid_count")["stderr"], f"{runtime} invalid value missing")
        assert_equal(get("double_dash")["exitCode"], 0, f"{runtime} double-dash exit")
        assert_equal(get("double_dash")["stdout"], "dash file\n", f"{runtime} double-dash output")
        assert_equal(get("root_help")["exitCode"], 0, f"{runtime} help exit")
        assert_equal(get("convert_help")["exitCode"], 0, f"{runtime} subcommand help exit")
        assert_equal(get("version")["exitCode"], 0, f"{runtime} version exit")
        assert_equal(get("version")["stdout"], "filex 1.0.0\n", f"{runtime} version output")

        for help_case in ("root_help", "convert_help"):
            snapshot = ROOT / "snapshots" / f"{runtime}-{help_case}.snap"
            assert_true(snapshot.exists(), f"missing help snapshot {snapshot}")
            assert_equal(
                get(help_case)["stdout"],
                snapshot.read_text(encoding="utf-8"),
                f"{runtime} {help_case} snapshot",
            )

        for case in EXPECTED_CONFIG_CASES:
            assert_equal(get(case)["exitCode"], 0, f"{runtime} {case} exit")
            assert_equal(get(case)["stdout"], EXPECTED_CONFIG_STDOUT[case], f"{runtime} {case} resolution")
            assert_equal(get(case)["stderr"], "", f"{runtime} {case} stderr")

        for case in EXPECTED_CASES:
            transcript = ROOT / get(case)["transcript"]
            assert_true(transcript.exists(), f"missing transcript {transcript}")

    for runtime, row in matrix["rows"].items():
        assert_equal(row["happyExit"], 0, f"{runtime} matrix happy exit")
        assert_equal(row["doubleDashExit"], 0, f"{runtime} matrix double-dash exit")
        assert_equal(row["businessErrorExit"], 3, f"{runtime} matrix business exit")
        assert_true(row["parseErrorsKeepStdoutEmpty"], f"{runtime} matrix stdout invariant")
        assert_true(row["usageErrorsShowUsage"], f"{runtime} matrix usage invariant")

    config_path = RESULTS / "config-precedence.json"
    assert_true(config_path.exists(), "missing derived config-precedence.json")
    config_payload = json.loads(config_path.read_text(encoding="utf-8"))
    assert_equal(config_payload["measurementCount"], len(EXPECTED_RUNTIMES) * len(EXPECTED_CONFIG_CASES), "config measurement count")
    scenarios = {item["id"]: item for item in config_payload["scenarios"]}
    assert_equal(set(scenarios), EXPECTED_CONFIG_CASES, "config scenario set")
    for case, expected_stdout in EXPECTED_CONFIG_STDOUT.items():
        scenario = scenarios[case]
        expected_output, expected_source = expected_stdout.strip().split()[0].split("=", 1)[1], expected_stdout.strip().split()[1].split("=", 1)[1]
        assert_true(scenario["consistent"], f"{case} results differ across runtimes")
        for runtime in EXPECTED_RUNTIMES:
            assert_equal(scenario["results"][runtime]["output"], expected_output, f"{case} {runtime} output")
            assert_equal(scenario["results"][runtime]["source"], expected_source, f"{case} {runtime} source")

    for filename in CONFIG_SVGS:
        asset = RESULTS / filename
        assert_true(asset.exists(), f"missing {filename}")
        assert_true(asset.stat().st_size > 1000, f"{filename} is suspiciously small")

    print(f"PASS: {len(runs)} measured CLI runs satisfy the evidence contract")
    return 0


if __name__ == "__main__":
    sys.exit(main())
