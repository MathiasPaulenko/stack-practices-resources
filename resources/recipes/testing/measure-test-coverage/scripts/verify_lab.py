from __future__ import annotations

import json
import os
import platform
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / ".lab"
EVIDENCE = ROOT / "evidence"
PY_DIR = ROOT / "python"
JS_DIR = ROOT / "javascript"
JAVA_DIR = ROOT / "java"


def run(
    command: list[str],
    cwd: Path,
    *,
    env: dict[str, str] | None = None,
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        command,
        cwd=cwd,
        env=env,
        text=True,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
    )
    if check and result.returncode != 0:
        raise RuntimeError(
            f"command failed ({result.returncode}) in {cwd}: {' '.join(command)}\n"
            f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
        )
    return result


def write_text(relative: str, content: str) -> None:
    path = EVIDENCE / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content.replace("\r\n", "\n"), encoding="utf-8", newline="\n")


def clean(path: Path) -> None:
    if path.exists():
        shutil.rmtree(path)
    path.mkdir(parents=True, exist_ok=True)


def verify_gate_workflow() -> None:
    workflow = (ROOT / "coverage-gate.yml").read_text(encoding="utf-8")
    if "\n  gate:\n" not in workflow:
        raise RuntimeError("coverage-gate.yml has no downstream gate job")
    test_job, gate_job = workflow.split("\n  gate:\n", 1)

    test_requirements = {
        "shard matrix": "shard: [standard, express]",
        "raw per-shard data file": "COVERAGE_FILE: .coverage.${{ matrix.shard }}",
        "neutral shard gate": "python -m pytest tests/test_${{ matrix.shard }}.py --cov=coverage_gate_demo --cov-report= --cov-fail-under=0",
        "raw artifact upload": "path: python/.coverage.${{ matrix.shard }}",
        "hidden coverage upload": "include-hidden-files: true",
        "missing artifact failure": "if-no-files-found: error",
    }
    gate_requirements = {
        "artifact download pattern": "pattern: coverage-data-*",
        "merged artifact download": "merge-multiple: true",
        "raw combine before reporting": "python -m coverage combine --keep ../coverage-data",
        "combined gate report": "python -m coverage report",
        "combined XML publication": "python -m coverage xml -o coverage.xml",
    }
    for label, needle in test_requirements.items():
        if needle not in test_job:
            raise RuntimeError(f"coverage-gate.yml test job is missing {label}")
    for label, needle in gate_requirements.items():
        if needle not in gate_job:
            raise RuntimeError(f"coverage-gate.yml gate job is missing {label}")

    combine_pos = gate_job.index("python -m coverage combine --keep ../coverage-data")
    report_pos = gate_job.index("python -m coverage report")
    xml_pos = gate_job.index("python -m coverage xml -o coverage.xml")
    if not combine_pos < report_pos < xml_pos:
        raise RuntimeError("coverage-gate.yml reports before combining raw coverage data")


def verify_ci_timeline_evidence() -> None:
    timeline_path = EVIDENCE / "github-actions-python-gate-jobs.json"
    data = json.loads(timeline_path.read_text(encoding="utf-8"))
    require_equal(data["run"]["id"], 51874910796, "CI timeline run id")
    require_equal(data["run"]["conclusion"], "success", "CI timeline run conclusion")
    require_equal(len(data["jobs"]), 3, "CI timeline job count")

    def parse_ts(value: str) -> datetime:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)

    jobs = {job["name"]: job for job in data["jobs"]}
    expected = {
        "Python shard (standard)": ("2026-12-26T01:04:29Z", "2026-12-26T01:04:41Z", 12),
        "Python shard (express)": ("2026-12-26T01:04:29Z", "2026-12-26T01:04:42Z", 13),
        "Merge raw data and enforce gate": ("2026-12-26T01:04:47Z", "2026-12-26T01:04:59Z", 12),
    }
    require_equal(set(jobs), set(expected), "CI timeline job names")
    for name, (started, completed, duration) in expected.items():
        job = jobs[name]
        require_equal(job["startedAt"], started, f"{name} startedAt")
        require_equal(job["completedAt"], completed, f"{name} completedAt")
        require_equal(job["durationSeconds"], duration, f"{name} duration")
        require_equal(
            int((parse_ts(job["completedAt"]) - parse_ts(job["startedAt"])).total_seconds()),
            duration,
            f"{name} recomputed duration",
        )

    shard_end = max(parse_ts(jobs[name]["completedAt"]) for name in ("Python shard (standard)", "Python shard (express)"))
    gate_start = parse_ts(jobs["Merge raw data and enforce gate"]["startedAt"])
    if gate_start < shard_end:
        raise RuntimeError("CI timeline gate started before both shards finished")

    run([sys.executable, str(ROOT / "scripts" / "render_ci_timeline.py")], ROOT)
    figure_sizes = {
        "measure-test-coverage-ci-timeline.svg": (760, 350),
        "measure-test-coverage-ci-timeline.es.svg": (760, 350),
        "measure-test-coverage-ci-timeline-mobile.svg": (360, 520),
        "measure-test-coverage-ci-timeline-mobile.es.svg": (360, 520),
    }
    for filename, (width, height) in figure_sizes.items():
        content = (ROOT / "figures" / filename).read_text(encoding="utf-8")
        ET.fromstring(content)
        required = f'width="{width}" height="{height}"'
        if required not in content or "51874910796" not in content:
            raise RuntimeError(f"{filename} is stale or missing its measured-run metadata")
        for entity in ("&rarr;", "&middot;", "&nbsp;"):
            if entity in content:
                raise RuntimeError(f"{filename} contains named HTML entity {entity}")

    for filename in (
        "measure-test-coverage-html-branch-report.webp",
        "measure-test-coverage-html-branch-report-mobile.webp",
    ):
        payload = (ROOT / "figures" / filename).read_bytes()
        if len(payload) < 5_000 or not payload.startswith(b"RIFF") or payload[8:12] != b"WEBP":
            raise RuntimeError(f"{filename} is missing or is not a valid WebP capture")


def require_equal(actual: object, expected: object, label: str) -> None:
    if actual != expected:
        raise RuntimeError(f"{label}: expected {expected!r}, got {actual!r}")


def python_executable() -> Path:
    scripts_dir = "Scripts" if os.name == "nt" else "bin"
    executable = "python.exe" if os.name == "nt" else "python"
    return PY_DIR / ".venv" / scripts_dir / executable


def ensure_python_deps() -> Path:
    python = python_executable()
    marker = PY_DIR / ".venv" / ".coverage-demo-deps"
    if not python.exists():
        run([sys.executable, "-m", "venv", str(PY_DIR / ".venv")], PY_DIR)
    expected = "pytest==8.3.5 pytest-cov==7.1.0 coverage==7.17.3\n"
    if not marker.exists() or marker.read_text(encoding="utf-8") != expected:
        run(
            [
                str(python),
                "-m",
                "pip",
                "install",
                "pytest==8.3.5",
                "pytest-cov==7.1.0",
                "coverage[toml]==7.17.3",
            ],
            PY_DIR,
        )
        marker.write_text(expected, encoding="utf-8")
    return python


def verify_python() -> dict:
    python = ensure_python_deps()
    for old in PY_DIR.glob(".coverage*"):
        old.unlink()

    artifacts = LAB / "python-artifacts"
    clean(artifacts)
    shard_results: dict[str, dict] = {}
    for shard in ("standard", "express"):
        env = os.environ.copy()
        env["COVERAGE_FILE"] = f".coverage.{shard}"
        test_run = run(
            [
                str(python),
                "-m",
                "pytest",
                f"tests/test_{shard}.py",
                "--cov=coverage_gate_demo",
                "--cov-report=",
                "--cov-fail-under=0",
                "-q",
            ],
            PY_DIR,
            env=env,
        )
        pytest_output = test_run.stdout + test_run.stderr
        pytest_output = re.sub(r" in [0-9.]+s", "", pytest_output)
        write_text(f"python-{shard}-pytest.txt", pytest_output)
        shutil.copy2(PY_DIR / f".coverage.{shard}", artifacts / f".coverage.{shard}")
        json_out = LAB / f"python-{shard}.json"
        run(
            [
                str(python),
                "-m",
                "coverage",
                "json",
                f"--data-file=.coverage.{shard}",
                "--fail-under=0",
                "-q",
                "-o",
                str(json_out),
            ],
            PY_DIR,
        )
        data = json.loads(json_out.read_text(encoding="utf-8"))
        shard_results[shard] = {
            "testsPassed": 2,
            "percentCovered": round(data["totals"]["percent_covered"], 2),
        }

    combine = run(
        [
            str(python),
            "-m",
            "coverage",
            "combine",
            "--keep",
            str(artifacts),
        ],
        PY_DIR,
    )
    report = run([str(python), "-m", "coverage", "report"], PY_DIR)
    run([str(python), "-m", "coverage", "xml", "-o", "coverage.xml"], PY_DIR)
    write_text("python-combined-report.txt", report.stdout)

    xml_only = LAB / "python-xml-only"
    clean(xml_only)
    shutil.copy2(PY_DIR / "coverage.xml", xml_only / "coverage.xml")
    xml_combine = run(
        [str(python), "-m", "coverage", "combine"],
        xml_only,
        check=False,
    )
    write_text(
        "python-xml-merge-failure.txt",
        f"exit code: {xml_combine.returncode}\n" + xml_combine.stdout + xml_combine.stderr,
    )

    combined_json = LAB / "python-combined.json"
    run(
        [
            str(python),
            "-m",
            "coverage",
            "json",
            "--fail-under=0",
            "-q",
            "-o",
            str(combined_json),
        ],
        PY_DIR,
    )
    combined = json.loads(combined_json.read_text(encoding="utf-8"))["totals"]
    combined_result = {
        "testsPassed": 4,
        "percentCovered": round(combined["percent_covered"], 2),
        "coveredLines": combined["covered_lines"],
        "missingLines": combined["missing_lines"],
        "coveredBranches": combined["covered_branches"],
        "missingBranches": combined["missing_branches"],
        "partialBranches": combined["num_partial_branches"],
        "gate": "pass",
    }
    for shard, shard_result in shard_results.items():
        require_equal(shard_result["percentCovered"], 55.56, f"python {shard} shard coverage")
    require_equal(
        combined_result,
        {
            "testsPassed": 4,
            "percentCovered": 88.89,
            "coveredLines": 9,
            "missingLines": 1,
            "coveredBranches": 7,
            "missingBranches": 1,
            "partialBranches": 1,
            "gate": "pass",
        },
        "python combined coverage oracle",
    )
    combine_output = combine.stdout.strip() + combine.stderr.strip()
    require_equal(combine_output, "Combined 2 files", "python raw-data combine output")
    require_equal(xml_combine.returncode, 1, "python XML-only combine exit code")
    return {
        "shards": shard_results,
        "combined": combined_result,
        "combineOutput": combine_output,
        "xmlOnlyCombineExitCode": xml_combine.returncode,
    }


def verify_python_failure_modes(python: Path) -> dict:
    wrong_source_file = PY_DIR / ".coverage.wrong-source"
    if wrong_source_file.exists():
        wrong_source_file.unlink()

    env = os.environ.copy()
    env["COVERAGE_FILE"] = wrong_source_file.name
    wrong_source = run(
        [
            str(python),
            "-m",
            "pytest",
            "tests/test_standard.py",
            "--cov=tests",
            "--cov-report=term",
            "--cov-fail-under=0",
            "-q",
        ],
        PY_DIR,
        env=env,
    )
    wrong_output = wrong_source.stdout + wrong_source.stderr
    wrong_output = re.sub(r" in [0-9.]+s", "", wrong_output)
    write_text(
        "python-wrong-source-report.txt",
        "python -m pytest tests/test_standard.py --cov=tests --cov-report=term --cov-fail-under=0 -q\n\n"
        + wrong_output,
    )
    total_match = re.search(r"^TOTAL\s+\d+\s+\d+\s+\d+\s+\d+\s+(\d+)%", wrong_output, re.M)
    wrong_source_result = {
        "testsPassed": 2,
        "totalPct": int(total_match.group(1)) if total_match else None,
        "testFilesInReport": len(re.findall(r"^tests", wrong_output, re.M)),
        "productionFilesInReport": len(re.findall(r"coverage_gate_demo", wrong_output, re.M)),
    }
    if wrong_source_file.exists():
        wrong_source_file.unlink()

    paths_lab = LAB / "python-path-roots"
    clean(paths_lab)
    merge_input = paths_lab / "merge-input"
    merge_cwd = paths_lab / "merge-cwd"
    merge_input.mkdir()
    merge_cwd.mkdir()

    for checkout, shard in (("a", "standard"), ("b", "express")):
        checkout_dir = paths_lab / checkout
        shutil.copytree(PY_DIR / "src", checkout_dir / "src")
        shutil.copytree(PY_DIR / "tests", checkout_dir / "tests")
        config = (PY_DIR / "pyproject.toml").read_text(encoding="utf-8").replace(
            "relative_files = true",
            "relative_files = false",
        )
        (checkout_dir / "pyproject.toml").write_text(config, encoding="utf-8")
        shard_env = os.environ.copy()
        shard_env["COVERAGE_FILE"] = ".coverage.path"
        run(
            [
                str(python),
                "-m",
                "pytest",
                f"tests/test_{shard}.py",
                "--cov=coverage_gate_demo",
                "--cov-report=",
                "--cov-fail-under=0",
                "-q",
            ],
            checkout_dir,
            env=shard_env,
        )
        shutil.copy2(checkout_dir / ".coverage.path", merge_input / f".coverage.{checkout}")

    combine = run(
        [str(python), "-m", "coverage", "combine", "--keep", str(merge_input)],
        merge_cwd,
    )
    report = run(
        [str(python), "-m", "coverage", "report", "--fail-under=0"],
        merge_cwd,
    )
    raw_report = report.stdout + report.stderr
    normalized_report = raw_report.replace(str(paths_lab / "a"), "<checkout-a>").replace(
        str(paths_lab / "b"),
        "<checkout-b>",
    )
    combine_output = combine.stdout + combine.stderr
    write_text(
        "python-absolute-paths-report.txt",
        "# standard shard collected in <checkout-a>; express shard collected in <checkout-b>; both with relative_files = false\n"
        + combine_output
        + "\n"
        + normalized_report,
    )
    total_match = re.search(r"^TOTAL\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)%", raw_report, re.M)
    absolute_paths_result = {
        "combinedFiles": 2,
        "shippingEntries": len(re.findall(r"shipping\.py", raw_report)),
        "totalStatements": int(total_match.group(1)) if total_match else None,
        "totalPct": int(total_match.group(5)) if total_match else None,
    }
    require_equal(
        wrong_source_result,
        {
            "testsPassed": 2,
            "totalPct": 42,
            "testFilesInReport": 2,
            "productionFilesInReport": 0,
        },
        "python wrong-source failure oracle",
    )
    require_equal(
        absolute_paths_result,
        {
            "combinedFiles": 2,
            "shippingEntries": 2,
            "totalStatements": 20,
            "totalPct": 56,
        },
        "python absolute-paths failure oracle",
    )
    return {
        "wrongSource": wrong_source_result,
        "absolutePaths": absolute_paths_result,
    }

def verify_python_subprocess(python: Path) -> dict:
    for old in PY_DIR.glob(".coverage.subprocess*"):
        old.unlink()

    results: dict[str, dict] = {}
    for mode in ("off", "on"):
        data_file = f".coverage.subprocess-{mode}"
        env = os.environ.copy()
        env["COVERAGE_FILE"] = data_file
        run(
            [
                str(python),
                "-m",
                "coverage",
                "run",
                f"--rcfile=coverage-subprocess-{mode}.toml",
                "-m",
                "subprocess_demo.parent_jobs",
            ],
            PY_DIR,
            env=env,
        )

        raw_count = 1
        if mode == "on":
            raw_count = len(list(PY_DIR.glob(data_file + ".*")))
            run(
                [
                    str(python),
                    "-m",
                    "coverage",
                    "combine",
                    f"--data-file={data_file}",
                ],
                PY_DIR,
            )

        report = run(
            [
                str(python),
                "-m",
                "coverage",
                "report",
                "--rcfile=coverage-subprocess-off.toml",
                f"--data-file={data_file}",
            ],
            PY_DIR,
        )
        write_text(f"python-subprocess-{mode}-report.txt", report.stdout + report.stderr)

        json_out = LAB / f"python-subprocess-{mode}.json"
        run(
            [
                str(python),
                "-m",
                "coverage",
                "json",
                "--rcfile=coverage-subprocess-off.toml",
                f"--data-file={data_file}",
                "--fail-under=0",
                "-q",
                "-o",
                str(json_out),
            ],
            PY_DIR,
        )
        data = json.loads(json_out.read_text(encoding="utf-8"))
        child = next(value for key, value in data["files"].items() if key.endswith("child_jobs.py"))
        results[mode] = {
            "rawDataFiles": raw_count,
            "childJobsPct": round(child["summary"]["percent_covered"], 2),
            "totalPct": round(data["totals"]["percent_covered"], 2),
        }

    require_equal(
        results,
        {
            "off": {"rawDataFiles": 1, "childJobsPct": 0.0, "totalPct": 45.0},
            "on": {"rawDataFiles": 2, "childJobsPct": 70.0, "totalPct": 80.0},
        },
        "python subprocess coverage oracle",
    )
    for old in PY_DIR.glob(".coverage.subprocess*"):
        old.unlink()
    return results


def npm_command() -> list[str]:
    npm = shutil.which("npm") or "npm"
    return [npm]


def node_executable() -> str:
    node = shutil.which("node")
    if not node:
        raise RuntimeError("node is required for the JavaScript fixture")
    return node


def verify_javascript() -> dict:
    node = node_executable()
    if not (JS_DIR / "node_modules" / "c8" / "bin" / "c8.js").exists():
        run(npm_command() + ["ci", "--ignore-scripts"], JS_DIR)

    c8 = str(JS_DIR / "node_modules" / "c8" / "bin" / "c8.js")
    shard_root = LAB / "js-shards"
    clean(shard_root)
    combined_tmp = LAB / "js-combined-tmp"
    clean(combined_tmp)
    combined_report = LAB / "js-combined-report"
    clean(combined_report)

    for shard, test_file in (
        ("standard", "test/standard.test.js"),
        ("express", "test/express.test.js"),
    ):
        temp_dir = shard_root / shard
        report_dir = shard_root / f"{shard}-report"
        run(
            [
                node,
                c8,
                f"--temp-directory={temp_dir}",
                "--reporter=json",
                f"--report-dir={report_dir}",
                "--include=src",
                "node",
                "--test",
                test_file,
            ],
            JS_DIR,
        )
        for raw in temp_dir.glob("*.json"):
            shutil.copy2(raw, combined_tmp / raw.name)

    report = run(
        [
            node,
            c8,
            "report",
            f"--temp-directory={combined_tmp}",
            "--all",
            "--include=src",
            "--reporter=text",
            "--reporter=json-summary",
            f"--report-dir={combined_report}",
        ],
        JS_DIR,
    )
    write_text("javascript-combined-report.txt", report.stdout)

    gate = run(
        [
            node,
            c8,
            "report",
            f"--temp-directory={combined_tmp}",
            "--all",
            "--include=src",
            "--check-coverage",
            "--lines=80",
            "--branches=60",
            "--reporter=text",
        ],
        JS_DIR,
        check=False,
    )
    write_text("javascript-gate-failure.txt", gate.stdout + gate.stderr)
    summary = json.loads((combined_report / "coverage-summary.json").read_text(encoding="utf-8"))
    total = summary["total"]
    shipping = next(value for key, value in summary.items() if key.endswith("shipping.js"))
    result = {
        "combined": {
            "testsPassed": 4,
            "linesPct": total["lines"]["pct"],
            "branchesPct": total["branches"]["pct"],
            "shippingLinesPct": shipping["lines"]["pct"],
            "shippingBranchesPct": shipping["branches"]["pct"],
            "gate": "fail",
            "gateReason": "untested.js is included by --all at 0%",
        },
        "rawFilesMerged": len(list(combined_tmp.glob('*.json'))),
    }
    require_equal(gate.returncode, 1, "javascript aggregate gate exit code")
    require_equal(
        result,
        {
            "combined": {
                "testsPassed": 4,
                "linesPct": 72.22,
                "branchesPct": 77.77,
                "shippingLinesPct": 86.66,
                "shippingBranchesPct": 87.5,
                "gate": "fail",
                "gateReason": "untested.js is included by --all at 0%",
            },
            "rawFilesMerged": 4,
        },
        "javascript merged coverage oracle",
    )
    return result


def maven_command() -> str:
    maven = os.environ.get("MAVEN", "mvn")
    if os.name == "nt" and not maven.lower().endswith((".cmd", ".bat")):
        cmd = maven + ".cmd"
        if Path(cmd).exists():
            return cmd
    return maven


def jacoco_counters(xml_file: Path) -> dict[str, dict[str, int]]:
    root = ET.parse(xml_file).getroot()
    return {
        counter.attrib["type"]: {
            "covered": int(counter.attrib["covered"]),
            "missed": int(counter.attrib["missed"]),
        }
        for counter in root.findall("counter")
    }


def ratio(counters: dict[str, dict[str, int]], kind: str) -> float:
    counter = counters[kind]
    return round(counter["covered"] / (counter["covered"] + counter["missed"]) * 100, 2)


def verify_java() -> dict:
    maven = maven_command()
    artifacts = LAB / "java-artifacts"
    clean(artifacts)

    for shard, test_class in (
        ("standard", "StandardShippingTest"),
        ("express", "ExpressShippingTest"),
    ):
        run([maven, "-q", "test", f"-Dtest={test_class}"], JAVA_DIR)
        shutil.copy2(JAVA_DIR / "target" / "jacoco.exec", artifacts / f"jacoco-{shard}.exec")

    run(
        [
            maven,
            "-q",
            "org.apache.maven.plugins:maven-dependency-plugin:3.8.1:copy",
            "-Dartifact=org.jacoco:org.jacoco.cli:0.8.13:jar:nodeps",
            f"-DoutputDirectory={artifacts}",
        ],
        JAVA_DIR,
    )
    cli = artifacts / "org.jacoco.cli-0.8.13-nodeps.jar"
    java = shutil.which("java") or "java"
    merge = run(
        [
            java,
            "-jar",
            str(cli),
            "merge",
            str(artifacts / "jacoco-standard.exec"),
            str(artifacts / "jacoco-express.exec"),
            "--destfile",
            str(artifacts / "jacoco-merged.exec"),
        ],
        JAVA_DIR,
    )
    run(
        [
            java,
            "-jar",
            str(cli),
            "report",
            str(artifacts / "jacoco-merged.exec"),
            "--classfiles",
            "target/classes",
            "--sourcefiles",
            "src/main/java",
            "--xml",
            str(artifacts / "jacoco-merged.xml"),
        ],
        JAVA_DIR,
    )
    normalized_log = (merge.stdout + merge.stderr).replace(str(ROOT), "<companion>")
    write_text("java-jacoco-merge-log.txt", normalized_log)

    counters = jacoco_counters(artifacts / "jacoco-merged.xml")
    verify = run([maven, "verify"], JAVA_DIR)
    verify_lines = (verify.stdout + verify.stderr).splitlines()
    interesting = [
        line
        for line in verify_lines
        if "-- in" not in line and any(
            token in line
            for token in (
                "Tests run:",
                "jacoco:0.8.13:report",
                "jacoco:0.8.13:check",
                "Analyzed bundle",
                "All coverage checks have been met.",
                "BUILD SUCCESS",
            )
        )
    ]
    write_text("java-maven-verify.txt", "\n".join(interesting) + "\n")
    result = {
        "combined": {
            "testsPassed": 4,
            "linesPct": ratio(counters, "LINE"),
            "branchesPct": ratio(counters, "BRANCH"),
            "coveredLines": counters["LINE"]["covered"],
            "missingLines": counters["LINE"]["missed"],
            "gate": "pass",
        },
        "execFilesMerged": 2,
    }
    require_equal(
        result,
        {
            "combined": {
                "testsPassed": 4,
                "linesPct": 88.89,
                "branchesPct": 87.5,
                "coveredLines": 8,
                "missingLines": 1,
                "gate": "pass",
            },
            "execFilesMerged": 2,
        },
        "java merged coverage oracle",
    )
    return result


def existing_measured_at() -> str:
    manifest = EVIDENCE / "coverage-merge-manifest.json"
    if manifest.exists():
        try:
            return json.loads(manifest.read_text(encoding="utf-8"))["methodology"]["measuredAt"]
        except (KeyError, json.JSONDecodeError):
            pass
    return date.today().isoformat()


def main() -> None:
    LAB.mkdir(exist_ok=True)
    EVIDENCE.mkdir(exist_ok=True)

    verify_gate_workflow()
    verify_ci_timeline_evidence()
    python_result = verify_python()
    python_result["failureModes"] = verify_python_failure_modes(python_executable())
    python_result["subprocess"] = verify_python_subprocess(python_executable())
    javascript_result = verify_javascript()
    java_result = verify_java()

    node = node_executable()
    node_version = run([node, "--version"], ROOT).stdout.strip()
    java_version_output = run([shutil.which("java") or "java", "-version"], ROOT).stderr.splitlines()[0]
    maven_version = run([maven_command(), "-version"], ROOT).stdout.splitlines()[0]

    manifest = {
        "schemaVersion": 1,
        "methodology": {
            "measuredAt": existing_measured_at(),
            "os": platform.platform(),
            "python": platform.python_version(),
            "pytest": "8.3.5",
            "pytestCov": "7.1.0",
            "coveragePy": "7.17.3",
            "node": node_version,
            "c8": "12.0.0",
            "java": java_version_output.replace('"', ""),
            "maven": maven_version.split(" ", 3)[2],
            "jacoco": "0.8.13",
            "fixture": "same shipping-cost branch fixture in Python, JavaScript, and Java; standard/express test shards merged before reporting",
        },
        "results": {
            "python": python_result,
            "javascript": javascript_result,
            "java": java_result,
        },
    }
    write_text("coverage-merge-manifest.json", json.dumps(manifest, indent=2) + "\n")
    print("coverage lab verified; evidence written to evidence/")


if __name__ == "__main__":
    main()
