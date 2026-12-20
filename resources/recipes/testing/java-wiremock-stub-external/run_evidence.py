#!/usr/bin/env python3
"""Run the WireMock harness and distill the evidence used by the recipe."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
EVIDENCE = RESULTS / "evidence"


def maven_command() -> tuple[list[str], str]:
    executable = "mvnw.cmd" if os.name == "nt" else "./mvnw"
    return [str(ROOT / executable), "test"], f"{executable} test"


def pom_versions() -> dict[str, str]:
    namespace = {"m": "http://maven.apache.org/POM/4.0.0"}
    pom = ET.parse(ROOT / "pom.xml").getroot()
    versions: dict[str, str] = {}
    for dependency in pom.findall(".//m:dependencies/m:dependency", namespace):
        artifact = dependency.findtext("m:artifactId", namespaces=namespace)
        version = dependency.findtext("m:version", namespaces=namespace)
        if artifact and version:
            versions[artifact] = version
    for plugin in pom.findall(".//m:build/m:plugins/m:plugin", namespace):
        artifact = plugin.findtext("m:artifactId", namespaces=namespace)
        version = plugin.findtext("m:version", namespaces=namespace)
        if artifact and version:
            versions[artifact] = version
    return versions


def surefire_totals() -> tuple[int, int, int, int, list[str]]:
    reports = sorted((ROOT / "target" / "surefire-reports").glob("*.txt"))
    tests = failures = errors = skipped = 0
    lines: list[str] = []
    pattern = re.compile(r"Tests run: (\d+), Failures: (\d+), Errors: (\d+), Skipped: (\d+)")
    for report in reports:
        text = report.read_text(encoding="utf-8", errors="replace")
        match = pattern.search(text)
        if not match:
            continue
        class_tests, class_failures, class_errors, class_skipped = map(int, match.groups())
        tests += class_tests
        failures += class_failures
        errors += class_errors
        skipped += class_skipped
        lines.append(f"{report.stem}: tests={class_tests}, failures={class_failures}, errors={class_errors}, skipped={class_skipped}")
    return tests, failures, errors, skipped, lines


def run_timeout_margin_probe() -> int:
    classpath_file = ROOT / "target" / "classpath.txt"
    maven = "mvnw.cmd" if os.name == "nt" else "./mvnw"
    build_cp = subprocess.run(
        [str(ROOT / maven), "-q", "dependency:build-classpath",
         "-Dmdep.outputFile=target/classpath.txt", "-Dmdep.includeScope=test"],
        cwd=ROOT, text=True, capture_output=True)
    if build_cp.returncode != 0 or not classpath_file.exists():
        sys.stderr.write(build_cp.stderr)
        return 1
    separator = ";" if os.name == "nt" else ":"
    classpath = separator.join(["target/classes", "target/test-classes", classpath_file.read_text(encoding="utf-8").strip()])
    probe = subprocess.run(
        ["java", "-cp", classpath, "example.TimeoutMarginProbe", "results"],
        cwd=ROOT, text=True, capture_output=True)
    sys.stdout.write(probe.stdout)
    if probe.returncode != 0:
        sys.stderr.write(probe.stderr)
    return probe.returncode


def main() -> int:
    command, display_command = maven_command()
    completed = subprocess.run(command, cwd=ROOT, text=True, capture_output=True)
    tests, failures, errors, skipped, report_lines = surefire_totals()

    java_version = "unknown"
    matrix_path = RESULTS / "failure-matrix.json"
    if matrix_path.exists():
        matrix = json.loads(matrix_path.read_text(encoding="utf-8"))
        java_version = matrix["methodology"]["javaVersion"]

    versions = pom_versions()
    transcript = [
        "Command: " + display_command,
        "WireMock: " + versions["wiremock"],
        "JUnit Jupiter: " + versions["junit-jupiter"],
        "Maven Surefire: " + versions["maven-surefire-plugin"],
        f"Java: {java_version}",
        f"Tests run: {tests}, Failures: {failures}, Errors: {errors}, Skipped: {skipped}",
        *report_lines,
        "",
    ]
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    (EVIDENCE / "mvn-test.txt").write_text("\n".join(transcript), encoding="utf-8", newline="\n")

    if completed.returncode != 0:
        sys.stdout.write(completed.stdout)
        sys.stderr.write(completed.stderr)
        return completed.returncode

    probe_code = run_timeout_margin_probe()
    if probe_code != 0:
        return probe_code

    render = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "render_timeout_margin_svg.py")],
        cwd=ROOT, text=True, capture_output=True)
    if render.returncode != 0:
        sys.stdout.write(render.stdout)
        sys.stderr.write(render.stderr)
        return render.returncode

    required = [
        RESULTS / "failure-matrix.json",
        RESULTS / "timeout-margin.csv",
        RESULTS / "timeout-margin-summary.json",
        RESULTS / "wiremock-timeout-margin.svg",
        RESULTS / "wiremock-timeout-margin-mobile.svg",
        RESULTS / "wiremock-timeout-margin.es.svg",
        RESULTS / "wiremock-timeout-margin-mobile.es.svg",
        EVIDENCE / "near-miss.txt",
        EVIDENCE / "stateful-sequence.txt",
        EVIDENCE / "templating-proof.txt",
        EVIDENCE / "mvn-test.txt",
    ]
    missing = [str(path.relative_to(ROOT)) for path in required if not path.exists()]
    if missing:
        print("missing evidence files: " + ", ".join(missing))
        return 1

    print(f"wiremock evidence: {tests} tests green; {len(report_lines)} test classes; evidence files refreshed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
