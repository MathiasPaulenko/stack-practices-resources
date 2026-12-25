from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from suite_lab.benchmark import summarize_runs
from suite_lab.cache_demo import run_cache_demo
from suite_lab.collision_demo import run_collision_demos
from suite_lab.generate_suite import SHAPE_SPECS, generate_suite
from suite_lab.pytest_env import isolated_pytest_env
from suite_lab.render_figures import render_all

ROOT = Path(__file__).resolve().parents[1]


def test_shape_specs_cover_the_three_required_suite_shapes() -> None:
    assert set(SHAPE_SPECS) == {"unit", "io", "setup-heavy"}
    assert SHAPE_SPECS["unit"].test_count == 240
    assert SHAPE_SPECS["io"].test_count == 144
    assert SHAPE_SPECS["setup-heavy"].test_count == 96
    assert all(spec.fast_share < 1 for spec in SHAPE_SPECS.values())


def test_generate_suite_creates_collectable_controlled_tests(tmp_path: Path) -> None:
    manifest = generate_suite(tmp_path)

    assert manifest["unit"]["test_count"] == 240
    assert (tmp_path / "generated" / "conftest.py").exists()

    import os

    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT)
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "generated/unit", "--collect-only", "-q"],
        cwd=tmp_path,
        env=env,
        text=True,
        capture_output=True,
        timeout=30,
        check=False,
    )

    assert result.returncode == 0, result.stderr + result.stdout
    assert "240 tests collected" in result.stdout


def test_summarize_runs_computes_median_and_speedup_against_serial() -> None:
    runs = [
        {"shape": "io", "configuration": "serial", "wall_seconds": 10.0, "returncode": 0},
        {"shape": "io", "configuration": "serial", "wall_seconds": 11.0, "returncode": 0},
        {"shape": "io", "configuration": "serial", "wall_seconds": 12.0, "returncode": 0},
        {"shape": "io", "configuration": "n4-load", "wall_seconds": 4.0, "returncode": 0},
        {"shape": "io", "configuration": "n4-load", "wall_seconds": 5.0, "returncode": 0},
        {"shape": "io", "configuration": "n4-load", "wall_seconds": 6.0, "returncode": 0},
    ]

    rows = summarize_runs(runs)
    n4 = next(row for row in rows if row["shape"] == "io" and row["configuration"] == "n4-load")

    assert n4["median_seconds"] == pytest.approx(5.0)
    assert n4["speedup_vs_serial"] == pytest.approx(2.2)
    assert n4["runs"] == 3


def test_xdist_safe_example_namespaces_resources_by_worker() -> None:
    source = (ROOT / "examples" / "xdist_safe_conftest.py").read_text(encoding="utf-8")

    assert "def worker_namespace(testrun_id: str, worker_id: str) -> str" in source
    assert "app-{worker_namespace}.sqlite3" in source
    assert "PYTEST_TESTRUN_ID" in source
    assert "tmp_path_factory" in source


def test_render_all_writes_localized_desktop_and_mobile_svgs(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    figures_dir = tmp_path / "figures"
    data_dir.mkdir()
    (data_dir / "benchmark-summary.json").write_text(
        json.dumps(
            {
                "rows": [
                    {
                        "shape": "unit",
                        "configuration": "serial",
                        "median_seconds": 2.0,
                        "speedup_vs_serial": 1.0,
                        "stdev_seconds": 0.1,
                        "runs": 3,
                    },
                    {
                        "shape": "unit",
                        "configuration": "n4-load",
                        "median_seconds": 1.0,
                        "speedup_vs_serial": 2.0,
                        "stdev_seconds": 0.1,
                        "runs": 3,
                    },
                ]
            }
        ),
        encoding="utf-8",
    )
    (data_dir / "coverage-summary.json").write_text(
        json.dumps(
            {
                "rows": [
                    {"shape": "unit", "mode": "off", "median_seconds": 2.0, "cost_vs_off": 1.0},
                    {"shape": "unit", "mode": "branch", "median_seconds": 3.0, "cost_vs_off": 1.5},
                ]
            }
        ),
        encoding="utf-8",
    )
    (data_dir / "methodology.json").write_text(
        json.dumps({"measuredAt": "2026-12-25", "python": "3.15.2", "pytest": "8.3.5", "xdist": "3.8.0"}),
        encoding="utf-8",
    )
    (data_dir / "timing-events.jsonl").write_text(
        '\n'.join(
            [
                json.dumps({"configuration": "n4-load", "shape": "unit", "worker": "gw0", "nodeid": "test_a.py::test_x[0]", "event": "start", "epoch": 1.0}),
                json.dumps({"configuration": "n4-load", "shape": "unit", "worker": "gw0", "nodeid": "test_a.py::test_x[0]", "event": "finish", "epoch": 2.0}),
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    (data_dir / "benchmark-runs.jsonl").write_text(
        '\n'.join(
            [
                json.dumps({"shape": "unit", "configuration": "serial", "wall_seconds": 2.0, "repetition": 0, "returncode": 0}),
                json.dumps({"shape": "unit", "configuration": "n4-load", "wall_seconds": 1.0, "repetition": 0, "returncode": 0}),
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    (data_dir / "coverage-runs.jsonl").write_text(
        '\n'.join(
            [
                json.dumps({"shape": "unit", "mode": "off", "wall_seconds": 2.0, "repetition": 0, "returncode": 0}),
                json.dumps({"shape": "unit", "mode": "branch", "wall_seconds": 2.4, "repetition": 0, "returncode": 0}),
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    command_prefix = "python -m pytest generated/unit -q"
    (data_dir / "hyperfine-scaling.json").write_text(
        json.dumps(
            {
                "results": [
                    {
                        "command": command_prefix,
                        "measurements": [{"exit_code": 0, "time_wall_clock": {"value": 2.0}}],
                    },
                    {
                        "command": command_prefix + " -n 4 --dist=load",
                        "measurements": [{"exit_code": 0, "time_wall_clock": {"value": 1.0}}],
                    },
                ]
            }
        ),
        encoding="utf-8",
    )

    written = render_all(data_dir=data_dir, figures_dir=figures_dir)

    names = {path.name for path in written}
    assert "pytest-runtime-scaling.svg" in names
    assert "pytest-runtime-scaling-mobile.es.svg" in names
    assert "pytest-benchmark-spread.svg" in names
    assert "pytest-instrument-validation-mobile.es.svg" in names
    assert "pytest-coverage-cost.svg" in names
    assert "pytest-coverage-spread.svg" in names
    assert "pytest-worker-schedule-mobile.svg" in names
    assert len(written) == 24


def test_collision_demo_captures_shared_failure_and_safe_fix(tmp_path: Path) -> None:
    import shutil

    shutil.copytree(ROOT / "suitepkg", tmp_path / "suitepkg")
    generate_suite(tmp_path)

    summary = run_collision_demos(tmp_path)

    assert summary["shared"]["returncode"] != 0
    assert summary["safe"]["returncode"] == 0
    shared_output = (tmp_path / "data" / "collisions" / "shared-xdist.txt").read_text(encoding="utf-8")
    safe_output = (tmp_path / "data" / "collisions" / "safe-xdist.txt").read_text(encoding="utf-8")
    assert "worker" in shared_output.lower() or "error" in shared_output.lower()
    assert "passed" in safe_output


def test_cache_demo_reruns_only_the_last_failed_test(tmp_path: Path) -> None:
    summary = run_cache_demo(tmp_path)

    assert summary["initial_returncode"] == 1
    assert summary["lastfailed_returncode"] == 0
    assert summary["lastfailed_selected"] == 1
    output = (tmp_path / "data" / "cache" / "lastfailed-run.txt").read_text(encoding="utf-8")
    assert "test_repaired_contract" in output
    assert "test_fast_contract" not in output


def run_pytest_ini_smoke(tmp_path: Path, test_source: str) -> subprocess.CompletedProcess[str]:
    import shutil

    shutil.copy(ROOT / "examples" / "pytest.ini", tmp_path / "pytest.ini")
    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    (tests_dir / "test_smoke.py").write_text(test_source, encoding="utf-8")
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-c", "pytest.ini"],
        cwd=tmp_path,
        env=isolated_pytest_env(),
        text=True,
        capture_output=True,
        timeout=30,
        check=False,
    )


def test_pytest_ini_example_executes_a_registered_fast_test(tmp_path: Path) -> None:
    result = run_pytest_ini_smoke(
        tmp_path,
        '''import pytest


@pytest.mark.fast
def test_fast():
    assert True
''',
    )

    assert result.returncode == 0, result.stderr + result.stdout
    assert "1 passed" in result.stdout


def test_pytest_ini_example_rejects_unregistered_markers(tmp_path: Path) -> None:
    result = run_pytest_ini_smoke(
        tmp_path,
        '''import pytest


@pytest.mark.unregistered
def test_bad():
    assert True
''',
    )

    assert result.returncode != 0
    assert "'unregistered' not found" in result.stderr + result.stdout


def test_github_actions_example_encodes_the_measured_fast_and_full_policy() -> None:
    import yaml

    document = yaml.safe_load((ROOT / "examples" / "github-actions-pytest.yml").read_text(encoding="utf-8"))

    assert document["permissions"] == {"contents": "read"}
    assert "github.run_id" in document["env"]["PYTEST_TESTRUN_ID"]
    assert "github.run_attempt" in document["env"]["PYTEST_TESTRUN_ID"]
    assert document["jobs"]["fast"]["if"] == "github.event_name == 'pull_request'"
    assert document["jobs"]["full"]["if"] == "github.event_name != 'pull_request'"

    fast_run = next(step["run"] for step in document["jobs"]["fast"]["steps"] if "run" in step and "pytest" in step["run"])
    full_run = next(step["run"] for step in document["jobs"]["full"]["steps"] if "run" in step and "pytest" in step["run"])

    assert "pytest -m fast" in fast_run
    assert "-n " not in fast_run
    assert "pytest -n 4 --dist=load" in full_run
    assert "--cov=suitepkg" in full_run
    assert "--cov-branch" in full_run


def test_github_actions_commands_run_in_a_minimal_project(tmp_path: Path) -> None:
    import shlex
    import shutil

    import yaml

    shutil.copy(ROOT / "examples" / "pytest.ini", tmp_path / "pytest.ini")
    (tmp_path / "suitepkg").mkdir()
    (tmp_path / "suitepkg" / "__init__.py").write_text("def contract():\n    return 1\n", encoding="utf-8")
    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    (tests_dir / "test_policy.py").write_text(
        '''import pytest

from suitepkg import contract


@pytest.mark.fast
def test_fast_contract():
    assert contract() == 1


@pytest.mark.slow
def test_slow_contract():
    assert contract() == 1
''',
        encoding="utf-8",
    )

    document = yaml.safe_load((ROOT / "examples" / "github-actions-pytest.yml").read_text(encoding="utf-8"))

    def command_for(job: str) -> list[str]:
        run = next(step["run"] for step in document["jobs"][job]["steps"] if "run" in step and "pytest" in step["run"])
        parts = shlex.split(" ".join(run.split()))
        return [sys.executable, "-m", "pytest", "-p", "xdist", "-p", "pytest_cov", *parts[1:]]

    fast = subprocess.run(
        command_for("fast"),
        cwd=tmp_path,
        env=isolated_pytest_env(),
        text=True,
        capture_output=True,
        timeout=30,
        check=False,
    )
    assert fast.returncode == 0, fast.stderr + fast.stdout
    assert "1 passed, 1 deselected" in fast.stdout
    assert (tmp_path / "junit-fast.xml").exists()

    full = subprocess.run(
        command_for("full"),
        cwd=tmp_path,
        env=isolated_pytest_env(),
        text=True,
        capture_output=True,
        timeout=30,
        check=False,
    )
    assert full.returncode == 0, full.stderr + full.stdout
    assert "2 passed" in full.stdout
    assert (tmp_path / "junit-full.xml").exists()
    assert (tmp_path / "coverage.xml").exists()


def test_xdist_safe_example_executes_under_two_workers(tmp_path: Path) -> None:
    import shutil

    shutil.copy(ROOT / "examples" / "xdist_safe_conftest.py", tmp_path / "conftest.py")
    (tmp_path / "test_xdist_safe_example.py").write_text(
        '''from __future__ import annotations


def test_worker_resources_are_namespaced(worker_database_path, worker_namespace) -> None:
    assert worker_namespace in str(worker_database_path)
    assert "-gw" in worker_namespace


def test_ephemeral_listener_uses_a_dynamic_port(ephemeral_tcp_listener) -> None:
    assert ephemeral_tcp_listener.getsockname()[1] > 0
''',
        encoding="utf-8",
    )

    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-n", "2", "--dist=load", "-p", "xdist"],
        cwd=tmp_path,
        env=isolated_pytest_env(),
        text=True,
        capture_output=True,
        timeout=30,
        check=False,
    )

    assert result.returncode == 0, result.stderr + result.stdout


def test_run_lab_help_exposes_hyperfine_run_count() -> None:
    result = subprocess.run(
        [sys.executable, "run_lab.py", "--help"],
        cwd=ROOT,
        text=True,
        capture_output=True,
        timeout=10,
        check=False,
    )

    assert result.returncode == 0
    assert "--hyperfine-runs" in result.stdout

