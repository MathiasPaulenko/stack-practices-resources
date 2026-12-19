"""Behavior tests for the pull-request documentation guard."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILDER = ROOT / "scripts" / "build_fixture_repo.py"
GUARD = ROOT / "docs_pr_guard.py"


def build_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    subprocess.run([sys.executable, str(BUILDER), "--output", str(repo)], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    return repo


def git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def run_guard(repo: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(GUARD), "--repo", str(repo), "--base", "main"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


def commit_file(repo: Path, path: str, content: str, message: str) -> None:
    target = repo / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8", newline="\n")
    git(repo, "add", path)
    git(repo, "-c", "user.name=Guard Test", "-c", "user.email=guard@example.com", "commit", "-m", message)


def test_guard_fails_when_source_changes_have_no_docs(tmp_path: Path) -> None:
    repo = build_repo(tmp_path)
    git(repo, "switch", "-c", "code-only")
    commit_file(repo, "src/app.py", "print('v5')\n", "change code")

    result = run_guard(repo)

    assert result.returncode == 1
    assert "documentation guard failed" in result.stdout
    assert "src/app.py" in result.stdout
    assert "docs-not-needed" in result.stdout


def test_guard_passes_when_source_and_docs_change_together(tmp_path: Path) -> None:
    repo = build_repo(tmp_path)
    git(repo, "switch", "-c", "code-and-docs")
    commit_file(repo, "src/app.py", "print('v5')\n", "change code")
    commit_file(repo, "docs/runbook.md", "# Runbook\n\nUpdated again.\n", "update runbook")

    result = run_guard(repo)

    assert result.returncode == 0
    assert "documentation guard passed" in result.stdout
    assert "source files: 1" in result.stdout
    assert "documentation files: 1" in result.stdout


def test_guard_passes_when_no_source_files_change(tmp_path: Path) -> None:
    repo = build_repo(tmp_path)
    git(repo, "switch", "-c", "docs-only")
    commit_file(repo, "docs/guide.md", "# Unowned guide\n\nMore detail.\n", "docs only")

    result = run_guard(repo)

    assert result.returncode == 0
    assert "no source files changed" in result.stdout


def test_guard_fails_when_source_changes_only_touch_release_notes(tmp_path: Path) -> None:
    repo = build_repo(tmp_path)
    git(repo, "switch", "-c", "release-notes-only")
    commit_file(repo, "src/app.py", "print('v5')\n", "change code")
    commit_file(repo, "docs/releases/1.0.1.md", "# Release 1.0.1\n\nAdd the fix.\n", "update release notes")

    result = run_guard(repo)

    assert result.returncode == 1
    assert "documentation files: 1" in result.stdout
    assert "non-release documentation files: 0" in result.stdout
    assert "release-note documentation only" in result.stdout
