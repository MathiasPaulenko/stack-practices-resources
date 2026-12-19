#!/usr/bin/env python3
"""Fail a pull request when source files change without non-release documentation files."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from docs_drift_audit import is_documentation_path, is_release_note_path, is_source_path


def run_git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or f"git {' '.join(args)} failed")
    return result.stdout


def changed_files(repo: Path, base: str) -> list[str]:
    merge_base = run_git(repo, "merge-base", base, "HEAD").strip()
    diff = run_git(repo, "diff", "--name-only", merge_base, "HEAD")
    return sorted(line for line in diff.splitlines() if line)


def evaluate(paths: list[str]) -> tuple[list[str], list[str], list[str]]:
    source = [path for path in paths if is_source_path(path)]
    docs = [path for path in paths if is_documentation_path(path)]
    nonrelease_docs = [path for path in docs if not is_release_note_path(path)]
    return source, docs, nonrelease_docs


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Check whether a pull request updates documentation when source files change.")
    parser.add_argument("--repo", type=Path, required=True, help="Path to the git repository")
    parser.add_argument("--base", required=True, help="Base ref used to compute the pull-request diff, for example origin/main")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    repo = args.repo.resolve()
    try:
        paths = changed_files(repo, args.base)
    except RuntimeError as error:
        print(f"error: {error}", file=sys.stderr)
        print("hint: checkout with enough history, usually fetch-depth: 0 in GitHub Actions", file=sys.stderr)
        return 2

    source, docs, nonrelease_docs = evaluate(paths)
    if not source:
        print("documentation guard passed")
        print("no source files changed")
        return 0

    print(f"source files: {len(source)}")
    print(f"documentation files: {len(docs)}")
    print(f"non-release documentation files: {len(nonrelease_docs)}")
    if nonrelease_docs:
        print("documentation guard passed")
        return 0

    print("documentation guard failed")
    if docs:
        print("source files changed with release-note documentation only:")
    else:
        print("source files changed without documentation:")
    for path in source:
        print(f"  {path}")
    print("update a relevant document in this pull request, or apply the docs-not-needed bypass your team has agreed to use")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
