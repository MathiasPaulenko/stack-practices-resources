#!/usr/bin/env python3
"""Run the collector behavior harness against several AssertJ versions."""

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import run_behavior_matrix as behavior

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
VERSION_EVIDENCE = RESULTS / "version-evidence"
TEMP_POM = ROOT / "pom-version-matrix.xml"
ASSERTJ_VERSIONS = ["3.23.1", "3.24.0", "3.25.3", "3.26.3", "3.27.7"]
CANONICAL_VERSION = "3.27.7"
EXCEPTION_SCENARIO = "multiple-exception-assertions"
EXPECTED_DIFFERENCES = {
    "3.23.1": {EXCEPTION_SCENARIO},
}
LEGACY_EXCEPTION_SIGNATURE = {
    "outcome": "failure",
    "failureType": "java.lang.AssertionError",
    "softFailures": 0,
}


def versioned_pom(version: str) -> str:
    text = (ROOT / "pom.xml").read_text(encoding="utf-8")
    canonical = behavior.pom_versions()["assertj-core"]
    pattern = r"(<artifactId>assertj-core</artifactId>\s*<version>)" + re.escape(canonical) + r"(</version>)"
    replaced, count = re.subn(pattern, lambda match: match.group(1) + version + match.group(2), text, count=1)
    if count != 1:
        raise RuntimeError("could not pin assertj-core version in temporary pom")
    return replaced


def clear_reports() -> None:
    behavior.REPORTS.mkdir(parents=True, exist_ok=True)
    for stale in behavior.REPORTS.glob("TEST-behavior.*.xml"):
        stale.unlink()
    for stale in behavior.REPORTS.glob("behavior.*.txt"):
        stale.unlink()


def parse_version_reports() -> tuple[list[dict], list[str]]:
    rows = []
    structural_problems = []
    for scenario in behavior.SCENARIOS:
        try:
            actual = behavior.analyze_report(behavior.scenario_report(scenario["className"]))
        except FileNotFoundError as exc:
            actual = behavior.empty_actual()
            structural_problems.append(f"{scenario['id']}: missing Surefire report: {exc}")
            mismatches = ["missing report"]
        else:
            mismatches = behavior.mismatches(actual, scenario["expected"])
        rows.append({
            "id": scenario["id"],
            "label": scenario["label"],
            "outcome": actual["outcome"],
            "tests": actual["tests"],
            "failures": actual["failures"],
            "errors": actual["errors"],
            "softFailures": actual["softFailures"],
            "failureType": actual["failureType"],
            "passedTestcases": actual["passedTestcases"],
            "matchesCanonicalExpectation": not mismatches,
            "canonicalMismatches": mismatches,
            "actual": actual,
        })
    return rows, structural_problems


def write_exception_evidence(version: str, rows: list[dict]) -> None:
    scenario = next(item for item in behavior.SCENARIOS if item["id"] == EXCEPTION_SCENARIO)
    row = next(item for item in rows if item["id"] == EXCEPTION_SCENARIO)
    directory = VERSION_EVIDENCE / f"assertj-{version}"
    directory.mkdir(parents=True, exist_ok=True)
    text = f"assertjVersion: {version}\n" + behavior.evidence_text(scenario, row["actual"])
    (directory / f"{EXCEPTION_SCENARIO}.txt").write_text(text, encoding="utf-8")


def public_row(row: dict) -> dict:
    return {key: row[key] for key in [
        "id", "label", "outcome", "tests", "failures", "errors", "softFailures",
        "failureType", "passedTestcases", "matchesCanonicalExpectation", "canonicalMismatches",
    ]}


def validate_versions(versions: list[dict], structural_problems: list[str]) -> list[str]:
    problems = list(structural_problems)
    for version_result in versions:
        version = version_result["version"]
        if version_result["mavenExitCode"] not in {0, 1}:
            problems.append(f"{version}: unexpected Maven exit code {version_result['mavenExitCode']}")
        differing = {row["id"] for row in version_result["scenarios"] if not row["matchesCanonicalExpectation"]}
        expected = EXPECTED_DIFFERENCES.get(version, set())
        if differing != expected:
            problems.append(f"{version}: expected canonical differences {sorted(expected)}, got {sorted(differing)}")
        if version in EXPECTED_DIFFERENCES:
            row = next(item for item in version_result["scenarios"] if item["id"] == EXCEPTION_SCENARIO)
            for key, expected_value in LEGACY_EXCEPTION_SIGNATURE.items():
                if row[key] != expected_value:
                    problems.append(f"{version}: legacy exception signature expected {key}={expected_value!r}, got {row[key]!r}")
    return problems


def main() -> int:
    RESULTS.mkdir(exist_ok=True)
    if VERSION_EVIDENCE.exists():
        shutil.rmtree(VERSION_EVIDENCE)
    VERSION_EVIDENCE.mkdir(parents=True)

    versions = []
    structural_problems = []
    java_version = "unknown"
    os_name = "unknown"
    try:
        for version in ASSERTJ_VERSIONS:
            TEMP_POM.write_text(versioned_pom(version), encoding="utf-8")
            clear_reports()
            command = [behavior.maven_command(), "-q", "-f", TEMP_POM.name, "-Dtest=behavior.*Scenario", "test"]
            completed = subprocess.run(command, cwd=ROOT, capture_output=True, encoding="utf-8", errors="replace")
            rows, parse_problems = parse_version_reports()
            structural_problems.extend(f"{version}: {problem}" for problem in parse_problems)
            write_exception_evidence(version, rows)
            if rows:
                java_version = rows[0]["actual"].get("javaVersion", java_version)
                os_name = rows[0]["actual"].get("osName", os_name)
            versions.append({
                "version": version,
                "mavenExitCode": completed.returncode,
                "matchingCanonicalExpectations": sum(1 for row in rows if row["matchesCanonicalExpectation"]),
                "scenarios": [public_row(row) for row in rows],
            })
    finally:
        TEMP_POM.unlink(missing_ok=True)

    problems = validate_versions(versions, structural_problems)
    canonical_versions = behavior.pom_versions()
    result = {
        "harness": {
            "command": "python run_version_matrix.py",
            "mavenCommandTemplate": "./mvnw -q -f pom-version-matrix.xml -Dtest=behavior.*Scenario test",
            "java": java_version,
            "os": os_name,
            "junitJupiter": canonical_versions.get("junit-jupiter"),
            "surefire": canonical_versions.get("maven-surefire-plugin"),
            "hamcrest": canonical_versions.get("hamcrest"),
            "assertjVersions": ASSERTJ_VERSIONS,
            "canonicalAssertjVersion": CANONICAL_VERSION,
        },
        "summary": {
            "versions": len(versions),
            "scenariosPerVersion": len(behavior.SCENARIOS),
            "cells": len(versions) * len(behavior.SCENARIOS),
            "fullyMatchingVersions": [item["version"] for item in versions if item["matchingCanonicalExpectations"] == len(behavior.SCENARIOS)],
            "knownDifferences": [
                {
                    "version": item["version"],
                    "scenario": row["id"],
                    "outcome": row["outcome"],
                    "failureType": row["failureType"],
                    "softFailures": row["softFailures"],
                }
                for item in versions
                for row in item["scenarios"]
                if not row["matchesCanonicalExpectation"]
            ],
        },
        "versions": versions,
    }
    (RESULTS / "version-matrix.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")

    total = len(behavior.SCENARIOS)
    print(f"version matrix: {len(versions)} AssertJ versions x {total} scenarios")
    for item in versions:
        print(f"  {item['version']}: {item['matchingCanonicalExpectations']}/{total} canonical matches")
    if problems:
        for problem in problems:
            print(f"version matrix problem: {problem}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
