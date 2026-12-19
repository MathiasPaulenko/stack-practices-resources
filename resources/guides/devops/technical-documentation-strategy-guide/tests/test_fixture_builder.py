"""The published fixture builder must recreate the repository used in the guide."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILDER = ROOT / "scripts" / "build_fixture_repo.py"
AUDIT = ROOT / "docs_drift_audit.py"


def test_fixture_builder_creates_the_documented_git_history(tmp_path: Path) -> None:
    repo = tmp_path / "fixture-repo"
    subprocess.run([sys.executable, str(BUILDER), "--output", str(repo)], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    log = subprocess.run(["git", "-C", str(repo), "log", "--format=%s"], check=True, stdout=subprocess.PIPE, text=True).stdout.splitlines()
    assert len(log) == 6
    assert "code and runbook" in log
    assert "code and release notes" in log

    audit = subprocess.run(
        [
            sys.executable,
            str(AUDIT),
            "--repo",
            str(repo),
            "--since-days",
            "120",
            "--stale-days",
            "180",
            "--as-of",
            "2025-10-01T00:00:00+00:00",
            "--format",
            "text",
        ],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    assert "code+docs commits: 2 (66.7%)" in audit.stdout
    assert "code+non-release docs commits: 1 (33.3%)" in audit.stdout
    assert "release-note files excluded: 1" in audit.stdout
    assert "stale: 1 (33.3%)" in audit.stdout
    assert "docs/guide.md" in audit.stdout
    assert "docs/releases/1.0.1.md" not in audit.stdout
