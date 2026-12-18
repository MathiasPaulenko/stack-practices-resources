#!/usr/bin/env python3
"""Run intentional soft-assertion scenarios and distill Surefire XML into stable evidence."""

import json
import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
EVIDENCE = RESULTS / "evidence"
REPORTS = ROOT / "target" / "surefire-reports"
SCENARIOS = json.loads((ROOT / "behavior-scenarios.json").read_text(encoding="utf-8"))


def maven_command() -> str:
    if os.name == "nt":
        wrapper = ROOT / "mvnw.cmd"
        return str(wrapper) if wrapper.exists() else "mvn.cmd"
    wrapper = ROOT / "mvnw"
    return str(wrapper) if wrapper.exists() else "mvn"


def pom_versions() -> dict:
    ns = {"m": "http://maven.apache.org/POM/4.0.0"}
    pom = ET.parse(ROOT / "pom.xml").getroot()
    versions = {}
    for dep in pom.findall(".//m:dependencies/m:dependency", ns):
        artifact = dep.findtext("m:artifactId", namespaces=ns)
        version = dep.findtext("m:version", namespaces=ns)
        if artifact in {"junit-jupiter", "assertj-core", "hamcrest", "javax.annotation-api"}:
            versions[artifact] = version
    for plugin in pom.findall(".//m:build/m:plugins/m:plugin", ns):
        artifact = plugin.findtext("m:artifactId", namespaces=ns)
        version = plugin.findtext("m:version", namespaces=ns)
        if artifact in {"maven-surefire-plugin", "assertj-assertions-generator-maven-plugin"}:
            versions[artifact] = version
    return versions


def wrapper_maven_version() -> str:
    props = ROOT / ".mvn" / "wrapper" / "maven-wrapper.properties"
    if not props.exists():
        return "system"
    match = re.search(r"apache-maven-(\d+\.\d+\.\d+)", props.read_text(encoding="utf-8"))
    return match.group(1) if match else "wrapper"


def scenario_report(class_name: str) -> ET.Element:
    path = REPORTS / f"TEST-behavior.{class_name}.xml"
    if not path.exists():
        raise FileNotFoundError(path)
    return ET.parse(path).getroot()


def parse_multiple_failure_count(message: str) -> int:
    match = re.search(r"Multiple Failures \((\d+) failures?\)", message)
    return int(match.group(1)) if match else 0


def analyze_report(root: ET.Element) -> dict:
    tests = int(root.attrib.get("tests", "0"))
    failures = int(root.attrib.get("failures", "0"))
    errors = int(root.attrib.get("errors", "0"))
    outcome = "error" if errors else "failure" if failures else "pass"
    failure_type = "none"
    report_parts = []
    soft_failures = 0
    passed_testcases = 0

    for testcase in root.findall("testcase"):
        children = [child for child in testcase if child.tag in {"failure", "error"}]
        if not children:
            passed_testcases += 1
        for child in children:
            if failure_type == "none":
                failure_type = child.attrib.get("type", child.tag)
            message = child.attrib.get("message", "")
            soft_failures += parse_multiple_failure_count(message)
            report_parts.append(f"{child.attrib.get('type', child.tag)}\n{message}".rstrip())

    properties = root.findall("./properties/property")
    return {
        "outcome": outcome,
        "tests": tests,
        "failures": failures,
        "errors": errors,
        "skipped": int(root.attrib.get("skipped", "0")),
        "softFailures": soft_failures,
        "failureType": failure_type,
        "passedTestcases": passed_testcases,
        "reportText": "\n\n".join(report_parts),
        "javaVersion": next((p.attrib.get("value") for p in properties if p.attrib.get("name") == "java.specification.version"), "unknown"),
        "osName": next((p.attrib.get("value") for p in properties if p.attrib.get("name") == "os.name"), "unknown"),
    }


def mismatches(actual: dict, expected: dict) -> list[str]:
    problems = []
    for key in ["outcome", "tests", "failures", "errors", "softFailures", "failureType", "passedTestcases"]:
        if key in expected and actual.get(key) != expected[key]:
            problems.append(f"{key}: expected {expected[key]!r}, got {actual.get(key)!r}")
    for needle in expected.get("contains", []):
        if needle not in actual["reportText"]:
            problems.append(f"missing expected report text {needle!r}")
    for needle in expected.get("notContains", []):
        if needle in actual["reportText"]:
            problems.append(f"unexpected report text {needle!r}")
    return problems


def evidence_text(scenario: dict, actual: dict) -> str:
    header = [
        f"scenario: {scenario['id']}",
        f"class: behavior.{scenario['className']}",
        f"tests={actual['tests']} failures={actual['failures']} errors={actual['errors']} skipped={actual['skipped']}",
        "",
    ]
    body = actual["reportText"] if actual["reportText"] else "No failure or error node appears in the Surefire XML report."
    return "\n".join(header) + body + "\n"


def empty_actual() -> dict:
    return {
        "outcome": "missing-report", "tests": 0, "failures": 0, "errors": 0, "skipped": 0,
        "softFailures": 0, "failureType": "none", "passedTestcases": 0, "reportText": "",
    }


def write_generated_tree() -> None:
    generated_root = ROOT / "target" / "generated-test-sources" / "assertj-assertions"
    files = sorted((generated_root / "domain").glob("*.java"))
    lines = ["target/generated-test-sources/assertj-assertions/", "└── domain/"]
    for index, path in enumerate(files):
        branch = "└──" if index == len(files) - 1 else "├──"
        lines.append(f"    {branch} {path.name}")
    (RESULTS / "generated-files.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    RESULTS.mkdir(exist_ok=True)
    if EVIDENCE.exists():
        shutil.rmtree(EVIDENCE)
    EVIDENCE.mkdir(parents=True)

    for stale in REPORTS.glob("TEST-behavior.*.xml"):
        stale.unlink()
    for stale in REPORTS.glob("behavior.*.txt"):
        stale.unlink()

    command = [maven_command(), "-q", "-Dtest=behavior.*Scenario", "test"]
    completed = subprocess.run(command, cwd=ROOT, capture_output=True, encoding="utf-8", errors="replace")
    write_generated_tree()

    rows = []
    problems_by_scenario = {}
    java_version = "unknown"
    os_name = "unknown"
    for scenario in SCENARIOS:
        try:
            actual = analyze_report(scenario_report(scenario["className"]))
        except FileNotFoundError as exc:
            actual = empty_actual()
            problems = [f"missing Surefire report: {exc}"]
        else:
            problems = mismatches(actual, scenario["expected"])
        java_version = actual.get("javaVersion", java_version)
        os_name = actual.get("osName", os_name)

        evidence_name = f"{scenario['id']}.txt"
        (EVIDENCE / evidence_name).write_text(evidence_text(scenario, actual), encoding="utf-8")
        rows.append({
            "id": scenario["id"],
            "className": scenario["className"],
            "label": scenario["label"],
            "mechanism": scenario["mechanism"],
            "proves": scenario["proves"],
            "outcome": actual["outcome"],
            "tests": actual["tests"],
            "failures": actual["failures"],
            "errors": actual["errors"],
            "softFailures": actual["softFailures"],
            "failureType": actual["failureType"],
            "evidenceFile": f"results/evidence/{evidence_name}",
            "matchesExpected": not problems,
        })
        if problems:
            problems_by_scenario[scenario["id"]] = problems

    versions = pom_versions()
    matched = sum(1 for row in rows if row["matchesExpected"])
    result = {
        "harness": {
            "command": "./mvnw -q -Dtest=behavior.*Scenario test",
            "mavenExitCode": completed.returncode,
            "maven": wrapper_maven_version(),
            "java": java_version,
            "os": os_name,
            "junitJupiter": versions.get("junit-jupiter"),
            "assertjCore": versions.get("assertj-core"),
            "surefire": versions.get("maven-surefire-plugin"),
            "hamcrest": versions.get("hamcrest"),
            "assertionsGenerator": versions.get("assertj-assertions-generator-maven-plugin"),
        },
        "summary": {
            "scenarios": len(rows),
            "matchedExpected": matched,
            "passingScenarios": sum(1 for row in rows if row["outcome"] == "pass"),
            "failingScenarios": sum(1 for row in rows if row["outcome"] == "failure"),
            "errorScenarios": sum(1 for row in rows if row["outcome"] == "error"),
        },
        "scenarios": rows,
    }
    (RESULTS / "behavior-matrix.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")

    print(f"behavior matrix: {matched}/{len(rows)} scenarios matched expected behavior; maven exit {completed.returncode}")
    if problems_by_scenario:
        for scenario_id, problems in problems_by_scenario.items():
            print(f"{scenario_id}:", file=sys.stderr)
            for problem in problems:
                print(f"  - {problem}", file=sys.stderr)
        return 1
    if completed.returncode not in {0, 1}:
        print(f"unexpected Maven exit code {completed.returncode}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
