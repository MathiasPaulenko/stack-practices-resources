#!/usr/bin/env python3
"""Audit documentation drift in a local git repository.

The audit is deliberately heuristic: it measures whether commits that touch source
files also touch documentation, separates release-note-only touches, reports the age
of maintained documentation files, and resolves ownership through CODEOWNERS or an
OWNERS file.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

SOURCE_EXTENSIONS = {
    ".c",
    ".cc",
    ".cpp",
    ".cs",
    ".go",
    ".h",
    ".hpp",
    ".java",
    ".js",
    ".jsx",
    ".kt",
    ".kts",
    ".mjs",
    ".php",
    ".py",
    ".rb",
    ".rs",
    ".scala",
    ".sh",
    ".swift",
    ".ts",
    ".tsx",
}
DOC_EXTENSIONS = {".md", ".mdx", ".rst", ".txt"}
EXCLUDED_PARTS = {
    ".git",
    "node_modules",
    "vendor",
    "dist",
    "build",
    "target",
    "fixtures",
    "__fixtures__",
    "testdata",
}
EXCLUDED_DOC_NAMES = {
    "changelog.md",
    "code_of_conduct.md",
    "contributing.md",
    "license.md",
    "license.rst",
    "pull_request_template.md",
    "security.md",
}


@dataclass(frozen=True)
class CodeownersRule:
    pattern: str
    owners: tuple[str, ...]
    regex: re.Pattern[str]


def split_path(path: str) -> list[str]:
    return [part for part in path.replace("\\", "/").split("/") if part]


def is_hidden_path(path: str) -> bool:
    parts = split_path(path)
    return any(part.startswith(".") for part in parts[:-1])


def is_documentation_path(path: str) -> bool:
    parts = split_path(path)
    if not parts:
        return False
    lowered_parts = [part.lower() for part in parts]
    basename = lowered_parts[-1]
    stem, extension = os.path.splitext(basename)
    if is_hidden_path(path):
        return False
    if any(part in EXCLUDED_PARTS for part in lowered_parts):
        return False
    if basename in EXCLUDED_DOC_NAMES or basename.startswith("changelog"):
        return False
    if extension == ".txt" and (basename.startswith("requirements") or basename.startswith("constraints")):
        return False
    in_docs_dir = "docs" in lowered_parts[:-1] or "documentation" in lowered_parts[:-1]
    if extension not in DOC_EXTENSIONS:
        return False
    if extension == ".txt" and not in_docs_dir:
        return False
    return in_docs_dir or stem.startswith("readme") or "runbook" in stem


def is_release_note_path(path: str) -> bool:
    """Return whether a documentation path is version-release notes rather than narrative/reference docs."""
    if not is_documentation_path(path):
        return False
    parts = split_path(path.lower())
    basename = parts[-1]
    return basename.startswith(("release-notes", "release_notes")) or any(
        part in {"releases", "release-notes", "release_notes"} for part in parts[:-1]
    )


def is_source_path(path: str) -> bool:
    parts = split_path(path)
    if not parts or is_hidden_path(path):
        return False
    lowered_parts = [part.lower() for part in parts]
    basename = lowered_parts[-1]
    if any(part in EXCLUDED_PARTS for part in lowered_parts):
        return False
    if basename.endswith(".min.js") or basename.endswith((".lock", ".sum")):
        return False
    return os.path.splitext(basename)[1] in SOURCE_EXTENSIONS


def glob_to_regex(pattern: str) -> re.Pattern[str]:
    i = 0
    rendered = ""
    while i < len(pattern):
        char = pattern[i]
        if char == "*":
            if pattern[i : i + 2] == "**":
                if pattern[i + 2 : i + 3] == "/":
                    rendered += "(?:.*/)?"
                    i += 3
                else:
                    rendered += ".*"
                    i += 2
            else:
                rendered += "[^/]*"
                i += 1
        elif char == "?":
            rendered += "[^/]"
            i += 1
        elif char == "[":
            end = pattern.find("]", i + 1)
            if end == -1:
                rendered += re.escape(char)
                i += 1
            else:
                rendered += pattern[i : end + 1]
                i = end + 1
        else:
            rendered += re.escape(char)
            i += 1
    return re.compile(rf"^{rendered}$")


def compile_codeowners_pattern(raw_pattern: str) -> re.Pattern[str]:
    pattern = raw_pattern.strip()
    anchored = pattern.startswith("/") or "/" in pattern
    pattern = pattern.lstrip("/")
    if pattern.endswith("/"):
        pattern += "**"
    if not anchored:
        pattern = "**/" + pattern
    return glob_to_regex(pattern)


def parse_codeowners(content: str) -> list[CodeownersRule]:
    rules: list[CodeownersRule] = []
    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        fields = line.split()
        if len(fields) < 2 or fields[0].startswith("!"):
            continue
        pattern, owners = fields[0], tuple(field for field in fields[1:] if field.startswith("@"))
        if owners:
            rules.append(CodeownersRule(pattern, owners, compile_codeowners_pattern(pattern)))
    return rules


def codeowners_for_path(path: str, rules: list[CodeownersRule]) -> tuple[str, ...]:
    matched: tuple[str, ...] = ()
    for rule in rules:
        if rule.regex.match(path):
            matched = rule.owners
    return matched


def owners_file_for_path(path: str, owners_paths: set[str]) -> str | None:
    parts = split_path(path)
    for depth in range(len(parts) - 1, -1, -1):
        prefix = "/".join(parts[:depth])
        candidate = f"{prefix}/OWNERS" if prefix else "OWNERS"
        if candidate in owners_paths:
            return candidate
    return None


def run_git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return result.stdout


def git_lines(repo: Path, *args: str) -> list[str]:
    return [line for line in run_git(repo, *args).splitlines() if line]


def read_codeowners(repo: Path) -> list[CodeownersRule]:
    for candidate in [".github/CODEOWNERS", "CODEOWNERS", "docs/CODEOWNERS"]:
        path = repo / candidate
        if path.exists():
            return parse_codeowners(path.read_text(encoding="utf-8"))
    return []


def parse_datetime(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def file_last_commit(repo: Path, path: str) -> str | None:
    result = subprocess.run(
        ["git", "-C", str(repo), "log", "-1", "--format=%cI", "--", path],
        check=False,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    value = result.stdout.strip()
    return value or None


def commit_files(repo: Path, commit: str) -> list[str]:
    parents = run_git(repo, "show", "-s", "--format=%P", commit).split()
    if parents:
        return git_lines(repo, "diff", "--name-only", parents[0], commit)
    return git_lines(repo, "diff-tree", "--root", "--no-commit-id", "--name-only", "-r", commit)


def audit_repo(repo: Path, since_days: int, stale_days: int, as_of: datetime) -> dict:
    tracked_files = git_lines(repo, "ls-files")
    all_documentation_paths = sorted(path for path in tracked_files if is_documentation_path(path))
    documentation_paths = [path for path in all_documentation_paths if not is_release_note_path(path)]
    release_note_paths = [path for path in all_documentation_paths if is_release_note_path(path)]
    rules = read_codeowners(repo)
    owners_paths = {path for path in tracked_files if split_path(path)[-1] == "OWNERS"}

    since_timestamp = as_of.timestamp() - since_days * 86400
    since_iso = datetime.fromtimestamp(since_timestamp, tz=timezone.utc).isoformat()
    commits = git_lines(repo, "log", f"--since={since_iso}", "--format=%H")
    commit_rows = []
    for commit in commits:
        files = commit_files(repo, commit)
        touches_code = any(is_source_path(path) for path in files)
        touches_docs = any(is_documentation_path(path) for path in files)
        touches_nonrelease_docs = any(
            is_documentation_path(path) and not is_release_note_path(path) for path in files
        )
        commit_rows.append(
            {
                "commit": commit,
                "touches_code": touches_code,
                "touches_docs": touches_docs,
                "touches_nonrelease_docs": touches_nonrelease_docs,
                "file_count": len(files),
            }
        )

    documentation_rows = []
    for path in documentation_paths:
        owners = codeowners_for_path(path, rules)
        owners_file = owners_file_for_path(path, owners_paths)
        owned = bool(owners or owners_file)
        last_commit = file_last_commit(repo, path)
        age_days = None
        stale = False
        if last_commit:
            commit_date = parse_datetime(last_commit).date()
            age_days = (as_of.date() - commit_date).days
            stale = age_days >= stale_days
        documentation_rows.append(
            {
                "path": path,
                "owned": owned,
                "owner_source": "codeowners" if owners else ("owners-file" if owners_file else None),
                "owners": list(owners),
                "owners_file": owners_file,
                "last_commit": last_commit,
                "age_days": age_days,
                "stale": stale,
            }
        )

    code_commits = sum(1 for row in commit_rows if row["touches_code"])
    code_and_docs_commits = sum(1 for row in commit_rows if row["touches_code"] and row["touches_docs"])
    code_and_nonrelease_docs_commits = sum(
        1 for row in commit_rows if row["touches_code"] and row["touches_nonrelease_docs"]
    )
    owned_files = sum(1 for row in documentation_rows if row["owned"])
    stale_files = sum(1 for row in documentation_rows if row["stale"])

    def percent(part: int, total: int) -> float:
        return round((part / total) * 100, 1) if total else 0.0

    return {
        "repository": str(repo),
        "as_of": as_of.isoformat().replace("+00:00", "Z"),
        "window_days": since_days,
        "stale_days": stale_days,
        "cochange": {
            "commits_analyzed": len(commit_rows),
            "code_commits": code_commits,
            "code_and_docs_commits": code_and_docs_commits,
            "cochange_rate": percent(code_and_docs_commits, code_commits),
            "code_and_nonrelease_docs_commits": code_and_nonrelease_docs_commits,
            "nonrelease_cochange_rate": percent(code_and_nonrelease_docs_commits, code_commits),
        },
        "summary": {
            "documentation_files": len(documentation_rows),
            "release_note_files": len(release_note_paths),
            "owned_files": owned_files,
            "ownership_rate": percent(owned_files, len(documentation_rows)),
            "stale_files": stale_files,
            "stale_rate": percent(stale_files, len(documentation_rows)),
        },
        "documentation_files": documentation_rows,
        "release_note_paths": release_note_paths,
        "commits": commit_rows,
    }


def format_text(report: dict) -> str:
    cochange = report["cochange"]
    summary = report["summary"]
    lines = [
        f"Docs drift audit: {report['repository']}",
        f"As of: {report['as_of']}",
        f"Window: last {report['window_days']} days; stale threshold: {report['stale_days']} days",
        "",
        "Code/docs co-change",
        f"  commits analyzed: {cochange['commits_analyzed']}",
        f"  code commits: {cochange['code_commits']}",
        f"  code+docs commits: {cochange['code_and_docs_commits']} ({cochange['cochange_rate']:.1f}%)",
        f"  code+non-release docs commits: {cochange['code_and_nonrelease_docs_commits']} ({cochange['nonrelease_cochange_rate']:.1f}%)",
        "",
        "Documentation inventory",
        f"  files: {summary['documentation_files']}",
        f"  release-note files excluded: {summary['release_note_files']}",
        f"  owned: {summary['owned_files']} ({summary['ownership_rate']:.1f}%)",
        f"  stale: {summary['stale_files']} ({summary['stale_rate']:.1f}%)",
    ]
    attention = [
        row
        for row in report["documentation_files"]
        if row["stale"] or not row["owned"]
    ]
    if attention:
        lines.extend(["", "Needs attention"])
        for row in attention:
            reasons = []
            if row["stale"]:
                reasons.append(f"stale {row['age_days']}d")
            elif row["age_days"] is not None:
                reasons.append(f"{row['age_days']}d")
            if not row["owned"]:
                reasons.append("unowned")
            lines.append(f"  {row['path']} - {', '.join(reasons)}")
    return "\n".join(lines) + "\n"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Audit documentation drift in a git repository.")
    parser.add_argument("--repo", type=Path, required=True, help="Path to the git repository to audit")
    parser.add_argument("--since-days", type=int, default=180, help="Commit window for co-change analysis")
    parser.add_argument("--stale-days", type=int, default=180, help="Age threshold for stale documentation")
    parser.add_argument("--as-of", help="ISO timestamp used as the audit date; defaults to current UTC time")
    parser.add_argument("--format", choices=["text", "json"], default="text")
    parser.add_argument("--output", type=Path, help="Write the report to this file instead of stdout")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    repo = args.repo.resolve()
    if not (repo / ".git").exists():
        print(f"error: {repo} is not a git repository", file=sys.stderr)
        return 2
    as_of = parse_datetime(args.as_of) if args.as_of else datetime.now(timezone.utc)
    report = audit_repo(repo, args.since_days, args.stale_days, as_of)
    report["repository"] = str(args.repo).replace("\\", "/")
    rendered = json.dumps(report, indent=2, ensure_ascii=False) + "\n" if args.format == "json" else format_text(report)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8", newline="\n")
    else:
        sys.stdout.write(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
