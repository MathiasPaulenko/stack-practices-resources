"""Behavior tests for the local docs-drift audit CLI."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "docs_drift_audit.py"


def run_git(repo: Path, *args: str, env: dict[str, str] | None = None) -> None:
    full_env = os.environ.copy()
    full_env.update(
        {
            "GIT_AUTHOR_NAME": "Docs Drift Fixture",
            "GIT_AUTHOR_EMAIL": "fixture@example.com",
            "GIT_COMMITTER_NAME": "Docs Drift Fixture",
            "GIT_COMMITTER_EMAIL": "fixture@example.com",
        }
    )
    if env:
        full_env.update(env)
    subprocess.run(["git", "-C", str(repo), *args], check=True, env=env or full_env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def commit_all(repo: Path, message: str, when: str) -> None:
    env = os.environ.copy()
    env.update(
        {
            "GIT_AUTHOR_NAME": "Docs Drift Fixture",
            "GIT_AUTHOR_EMAIL": "fixture@example.com",
            "GIT_COMMITTER_NAME": "Docs Drift Fixture",
            "GIT_COMMITTER_EMAIL": "fixture@example.com",
            "GIT_AUTHOR_DATE": when,
            "GIT_COMMITTER_DATE": when,
        }
    )
    subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-m", message], check=True, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def write(repo: Path, relative: str, content: str) -> None:
    path = repo / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")


@pytest.fixture()
def drift_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "fixture-repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-b", "main", str(repo)], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    write(repo, ".github/CODEOWNERS", "/README.md @platform\n/docs/runbook.md @oncall\n")
    write(repo, "README.md", "# Service\n")
    write(repo, "docs/runbook.md", "# Runbook\n")
    write(repo, "src/app.py", "print('v1')\n")
    commit_all(repo, "initial service", "2025-01-10T12:00:00+00:00")

    write(repo, "src/app.py", "print('v2')\n")
    commit_all(repo, "code only one", "2025-06-01T12:00:00+00:00")

    write(repo, "src/app.py", "print('v3')\n")
    write(repo, "docs/runbook.md", "# Runbook\n\nUpdated mitigation.\n")
    commit_all(repo, "code and runbook", "2025-07-01T12:00:00+00:00")

    write(repo, "docs/guide.md", "# Unowned guide\n")
    commit_all(repo, "add guide", "2025-08-01T12:00:00+00:00")

    write(repo, "src/app.py", "print('v4')\n")
    commit_all(repo, "code only two", "2025-09-01T12:00:00+00:00")
    return repo


def run_audit(repo: Path) -> dict:
    result = subprocess.run(
        [
            sys.executable,
            str(CLI),
            "--repo",
            str(repo),
            "--since-days",
            "120",
            "--stale-days",
            "180",
            "--as-of",
            "2025-10-01T00:00:00+00:00",
            "--format",
            "json",
        ],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    return json.loads(result.stdout)


def test_audit_reports_cochange_for_code_commits(drift_repo: Path) -> None:
    report = run_audit(drift_repo)

    assert report["cochange"]["code_commits"] == 2
    assert report["cochange"]["code_and_docs_commits"] == 1
    assert report["cochange"]["cochange_rate"] == pytest.approx(50.0)
    assert report["cochange"]["code_and_nonrelease_docs_commits"] == 1
    assert report["cochange"]["nonrelease_cochange_rate"] == pytest.approx(50.0)


def test_audit_reports_documentation_inventory_and_ownership(drift_repo: Path) -> None:
    report = run_audit(drift_repo)

    files = {item["path"]: item for item in report["documentation_files"]}
    assert set(files) == {"README.md", "docs/guide.md", "docs/runbook.md"}
    assert files["README.md"]["owned"] is True
    assert files["docs/runbook.md"]["owned"] is True
    assert files["docs/guide.md"]["owned"] is False
    assert report["summary"]["documentation_files"] == 3
    assert report["summary"]["release_note_files"] == 0
    assert report["summary"]["owned_files"] == 2


def test_audit_marks_files_stale_from_last_commit_date(drift_repo: Path) -> None:
    report = run_audit(drift_repo)

    files = {item["path"]: item for item in report["documentation_files"]}
    assert files["README.md"]["age_days"] == 264
    assert files["README.md"]["stale"] is True
    assert files["docs/runbook.md"]["age_days"] == 92
    assert files["docs/runbook.md"]["stale"] is False
    assert files["docs/guide.md"]["age_days"] == 61
    assert files["docs/guide.md"]["stale"] is False
    assert report["summary"]["stale_files"] == 1


def test_merge_commit_files_use_the_first_parent_diff(tmp_path: Path) -> None:
    repo = tmp_path / "merge-repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-b", "main", str(repo)], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    write(repo, "src/app.py", "print('base')\n")
    commit_all(repo, "base", "2025-09-01T12:00:00+00:00")

    run_git(repo, "switch", "-c", "feature")
    write(repo, "src/feature.py", "print('feature')\n")
    write(repo, "docs/feature.md", "# Feature\n")
    commit_all(repo, "feature work", "2025-09-02T12:00:00+00:00")

    run_git(repo, "switch", "main")
    write(repo, "src/main.py", "print('main')\n")
    commit_all(repo, "main work", "2025-09-03T12:00:00+00:00")
    run_git(repo, "merge", "--no-ff", "feature", "-m", "merge feature")

    sys.path.insert(0, str(ROOT))
    from docs_drift_audit import commit_files

    merge_sha = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "HEAD"],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    ).stdout.strip()
    files = commit_files(repo, merge_sha)
    assert "src/feature.py" in files
    assert "docs/feature.md" in files
    assert "src/main.py" not in files


def test_documentation_classifier_excludes_dependency_manifests() -> None:
    sys.path.insert(0, str(ROOT))
    from docs_drift_audit import is_documentation_path

    assert is_documentation_path("docs/howto/deploy.txt") is True
    assert is_documentation_path("docs/requirements.txt") is False
    assert is_documentation_path("docs/requirements-dev.txt") is False
    assert is_documentation_path("docs/constraints.txt") is False


def test_release_note_classifier_separates_version_notes_from_other_docs() -> None:
    sys.path.insert(0, str(ROOT))
    from docs_drift_audit import is_release_note_path

    assert is_release_note_path("docs/en/docs/release-notes.md") is True
    assert is_release_note_path("docs/releases/6.1.4.txt") is True
    assert is_release_note_path("docs/howto/custom-lookups.txt") is False
    assert is_release_note_path("src/releases/generated.py") is False
