#!/usr/bin/env python3
"""Collect a small, reproducible dataset of public GitHub bug reports.

Requires the GitHub CLI (`gh`) because unauthenticated search rate limits are too
low for the comment fetches. The output deliberately stores metadata and boolean
classifications, not full issue bodies.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import subprocess
import sys
import time
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

REPOSITORIES = {
    "microsoft/vscode": {
        "bug_label": "bug",
        "info_labels": ["info-needed", "repro-steps-needed"],
    },
    "microsoft/TypeScript": {
        "bug_label": "Bug",
        "info_labels": ["Needs More Info"],
    },
    "eslint/eslint": {
        "bug_label": "bug",
        "info_labels": ["needs info", "repro:needed"],
    },
    "denoland/deno": {
        "bug_label": "bug",
        "info_labels": ["needs info"],
    },
    "astral-sh/ruff": {
        "bug_label": "bug",
        "info_labels": ["needs-info"],
    },
}

MAINTAINER_ASSOCIATIONS = {"OWNER", "MEMBER", "COLLABORATOR", "CONTRIBUTOR"}


def gh_api(path: str) -> dict | list:
    result = subprocess.run(
        ["gh", "api", path],
        check=True,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    return json.loads(result.stdout)


def parse_time(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def hours_between(start: str | None, end: str | None) -> float | None:
    a = parse_time(start)
    b = parse_time(end)
    if not a or not b:
        return None
    return round((b - a).total_seconds() / 3600, 2)


def numbered_steps(body: str) -> int:
    return len(re.findall(r"(?im)^\s*\d+[.)]\s+\S", body))


def has_any(body: str, patterns: list[str]) -> bool:
    return any(re.search(pattern, body, re.IGNORECASE | re.DOTALL) for pattern in patterns)


def classify_report(body: str) -> dict[str, bool]:
    body = re.sub(r"<!--.*?-->", "", body or "", flags=re.DOTALL)
    repro_section = bool(re.search(r"(?i)steps to reproduce|reproduction steps|how to reproduce|what did you do|minimal reproducible example|playground link", body))
    repro_shape = numbered_steps(body) >= 2 or "```" in body or bool(re.search(r"(?i)(eslint|typescriptlang)\.org/(?:play|playground)", body))
    environmentish = has_any(
        body,
        [
            r"\b(?:os|operating system|platform|device|browser|runtime)\b\s*[:.]",
            r"\bwindows\b|\bmacos\b|\blinux\b|\bubuntu\b|\bios\b|\bandroid\b",
            r"\bnode(?:\.js)? version\b|\bdeno\s+\d|\beslint version\b|\bvscode version\b|\btypescript version\b",
        ],
    )
    return {
        "has_repro_steps": (repro_section and repro_shape) or numbered_steps(body) >= 2,
        "has_expected_actual": bool(re.search(r"(?i)expected", body) and re.search(r"(?i)actual|happened", body)),
        "has_environment": environmentish,
        "has_version": bool(re.search(r"(?i)(?:versions?|release|commit|build|v)\s*[:= ]+\s*v?\d+\.\d+", body)),
        "has_evidence": has_any(
            body,
            [
                r"```[\s\S]{20,}```",
                r"stack trace|traceback|exception|error message|error output",
                r"screenshot|screen recording|recording|attached|uploads/",
                r"request[_ -]?id|trace[_ -]?id|correlation[_ -]?id",
            ],
        ),
        "has_frequency": has_any(body, [r"\bfrequency\b", r"\balways\b", r"\bevery time\b", r"\bintermittent\b", r"\boccasionally\b", r"\b\d+\s*(?:of|/)\s*\d+\b", r"\bonly once\b"]),
        "has_workaround": bool(re.search(r"(?i)workaround", body)),
        "has_regression_boundary": has_any(body, [r"\bregression\b", r"\bworked in\b", r"\bused to work\b", r"\bfirst bad\b", r"\blast good\b", r"\bsince v?\d+\.\d+", r"\bbisect"]),
    }


def median(values: list[float]) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2:
        return round(ordered[mid], 2)
    return round((ordered[mid - 1] + ordered[mid]) / 2, 2)


def search_issues(query: str, limit: int) -> list[dict]:
    path = "search/issues?q=" + urllib.parse.quote(query) + f"&per_page={limit}&sort=created&order=desc"
    return gh_api(path).get("items", [])[:limit]


def make_general_query(repo: str, config: dict[str, object], since: str, until: str) -> str:
    exclusions = " ".join(f'-label:"{label}"' for label in config["info_labels"])
    return f'repo:{repo} is:issue is:closed label:"{config["bug_label"]}" {exclusions} created:{since}..{until}'


def make_info_query(repo: str, config: dict[str, object], info_label: str, since: str, until: str) -> str:
    return f'repo:{repo} is:issue label:"{config["bug_label"]}" label:"{info_label}" created:{since}..{until}'


def collect_rows(repo: str, issues: list[dict], cohort: str, info_labels: list[str]) -> list[dict]:
    rows: list[dict] = []
    for issue in issues:
        number = issue["number"]
        comments = gh_api(f"repos/{repo}/issues/{number}/comments?per_page=100")
        maintainer_comments = [
            comment
            for comment in comments
            if comment.get("author_association") in MAINTAINER_ASSOCIATIONS
            and not comment.get("user", {}).get("login", "").endswith("[bot]")
        ]
        first_maintainer = maintainer_comments[0] if maintainer_comments else None
        labels = [label_obj["name"] for label_obj in issue.get("labels", [])]
        duplicate = issue.get("state_reason") == "duplicate" or any("duplicate" in label.lower() for label in labels)
        if not duplicate:
            duplicate = any(re.search(r"(?i)\bduplicate of\s+#\d+", comment.get("body", "")) for comment in maintainer_comments)

        flags = classify_report(issue.get("body") or "")
        core_complete = sum(
            1
            for key in ["has_repro_steps", "has_expected_actual", "has_environment", "has_version", "has_evidence"]
            if flags[key]
        )
        rows.append(
            {
                "repo": repo,
                "cohort": cohort,
                "issue_number": number,
                "title": issue.get("title", "").replace("\n", " "),
                "url": issue.get("html_url", ""),
                "state": issue.get("state", ""),
                "created_at": issue.get("created_at", ""),
                "closed_at": issue.get("closed_at", ""),
                "resolution_days": round((hours_between(issue.get("created_at"), issue.get("closed_at")) or 0) / 24, 2),
                "comments_count": issue.get("comments", 0),
                "maintainer_comments": len(maintainer_comments),
                "first_maintainer_response_hours": hours_between(issue.get("created_at"), first_maintainer.get("created_at") if first_maintainer else None),
                "needs_info_label": any(label in labels for label in info_labels),
                "duplicate": duplicate,
                "core_complete_count": core_complete,
                "labels": "|".join(labels),
                **flags,
            }
        )
        time.sleep(0.15)
    return rows


def collect_repo(repo: str, config: dict[str, object], general_size: int, info_size: int, since: str, until: str) -> list[dict]:
    rows: list[dict] = []
    seen: set[int] = set()
    info_labels = list(config["info_labels"])

    general_issues = search_issues(make_general_query(repo, config, since, until), general_size)
    for row in collect_rows(repo, general_issues, "general", info_labels):
        seen.add(row["issue_number"])
        rows.append(row)

    if info_size and info_labels:
        info_issues_by_number: dict[int, dict] = {}
        per_label = max(1, info_size // len(info_labels) + 1)
        for info_label in info_labels:
            for issue in search_issues(make_info_query(repo, config, info_label, since, until), per_label):
                info_issues_by_number.setdefault(issue["number"], issue)
        selected = sorted(info_issues_by_number.values(), key=lambda item: item["created_at"], reverse=True)[:info_size]
        for row in collect_rows(repo, selected, "needs-info", info_labels):
            if row["issue_number"] not in seen:
                rows.append(row)
    return rows


def field_rates(rows: list[dict]) -> dict[str, float]:
    keys = [
        "has_repro_steps",
        "has_expected_actual",
        "has_environment",
        "has_version",
        "has_evidence",
        "has_frequency",
        "has_workaround",
        "has_regression_boundary",
    ]
    if not rows:
        return {key: 0 for key in keys}
    return {key: round(sum(row[key] for row in rows) / len(rows), 3) for key in keys}


def summarize(rows: list[dict], since: str, until: str) -> dict:
    summary = {
        "extracted_at": datetime.now(timezone.utc).date().isoformat(),
        "created_range": {"since": since, "until": until},
        "sample_size": len(rows),
        "method_note": "Recent public GitHub issues. Field booleans are heuristic; needs-info cohort membership comes from repository labels.",
        "repos": {},
        "cohorts": {},
    }
    for repo in sorted({row["repo"] for row in rows}):
        subset = [row for row in rows if row["repo"] == repo]
        summary["repos"][repo] = {
            "count": len(subset),
            "needs_info_count": sum(row["cohort"] == "needs-info" for row in subset),
        }
    for cohort in ["general", "needs-info"]:
        subset = [row for row in rows if row["cohort"] == cohort]
        response_values = [row["first_maintainer_response_hours"] for row in subset if row["first_maintainer_response_hours"] is not None]
        summary["cohorts"][cohort] = {
            "count": len(subset),
            "field_rates": field_rates(subset),
            "duplicate_rate": round(sum(row["duplicate"] for row in subset) / len(subset), 3) if subset else 0,
            "closed_count": sum(row["state"] == "closed" for row in subset),
            "maintainer_response_count": len(response_values),
            "median_first_maintainer_response_hours": median(response_values),
        }
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Collect the public bug-report dataset.")
    parser.add_argument("--sample-per-repo", type=int, default=10, help="recent closed reports per repository without needs-info labels")
    parser.add_argument("--needs-info-per-repo", type=int, default=6, help="maximum labeled needs-info reports per repository")
    parser.add_argument("--since", default="2025-01-01")
    parser.add_argument("--until", default="2026-09-30")
    parser.add_argument("--output-dir", type=Path, default=Path("dataset"))
    args = parser.parse_args()

    rows: list[dict] = []
    for repo, config in REPOSITORIES.items():
        print(f"collecting {repo}", file=sys.stderr)
        rows.extend(collect_repo(repo, config, args.sample_per_repo, args.needs_info_per_repo, args.since, args.until))

    args.output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = args.output_dir / "public-bug-reports.csv"
    fieldnames = list(rows[0].keys()) if rows else []
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    summary = summarize(rows, args.since, args.until)
    summary_path = args.output_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {csv_path} and {summary_path}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
