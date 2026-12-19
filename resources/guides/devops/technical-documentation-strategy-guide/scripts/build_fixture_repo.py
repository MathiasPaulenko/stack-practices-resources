#!/usr/bin/env python3
"""Build the deterministic drift fixture used by the guide and tests."""

from __future__ import annotations

import argparse
import os
import subprocess
from pathlib import Path

GIT_ENV = {
    "GIT_AUTHOR_NAME": "Docs Drift Fixture",
    "GIT_AUTHOR_EMAIL": "fixture@example.com",
    "GIT_COMMITTER_NAME": "Docs Drift Fixture",
    "GIT_COMMITTER_EMAIL": "fixture@example.com",
}


def write(repo: Path, relative: str, content: str) -> None:
    path = repo / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")


def run(repo: Path, *args: str, env: dict[str, str] | None = None) -> None:
    full_env = os.environ.copy()
    full_env.update(GIT_ENV)
    if env:
        full_env.update(env)
    subprocess.run(["git", "-C", str(repo), *args], check=True, env=full_env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def commit_all(repo: Path, message: str, when: str) -> None:
    env = {
        "GIT_AUTHOR_DATE": when,
        "GIT_COMMITTER_DATE": when,
    }
    run(repo, "add", "-A", env=env)
    run(repo, "commit", "-m", message, env=env)


def build_fixture(output: Path) -> None:
    if output.exists() and any(output.iterdir()):
        raise SystemExit(f"error: {output} already exists and is not empty")
    output.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-b", "main", str(output)], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    write(output, ".github/CODEOWNERS", "/README.md @platform\n/docs/runbook.md @oncall\n")
    write(output, "README.md", "# Service\n")
    write(output, "docs/runbook.md", "# Runbook\n")
    write(output, "src/app.py", "print('v1')\n")
    commit_all(output, "initial service", "2025-01-10T12:00:00+00:00")

    write(output, "src/app.py", "print('v2')\n")
    commit_all(output, "code only one", "2025-06-01T12:00:00+00:00")

    write(output, "src/app.py", "print('v3')\n")
    write(output, "docs/runbook.md", "# Runbook\n\nUpdated mitigation.\n")
    commit_all(output, "code and runbook", "2025-07-01T12:00:00+00:00")

    write(output, "docs/guide.md", "# Unowned guide\n")
    commit_all(output, "add guide", "2025-08-01T12:00:00+00:00")

    write(output, "src/app.py", "print('v4')\n")
    commit_all(output, "code only two", "2025-09-01T12:00:00+00:00")

    write(output, "src/app.py", "print('v4.1')\n")
    write(output, "docs/releases/1.0.1.md", "# Release 1.0.1\n\nFix a regression in startup.\n")
    commit_all(output, "code and release notes", "2025-09-10T12:00:00+00:00")


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the deterministic documentation-drift fixture repository.")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    build_fixture(args.output)
    print(f"built fixture at {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
