#!/usr/bin/env python3
"""Collect a reproducible dataset of public GitHub user stories.

The collector scans fixed repositories over fixed creation windows, selects an
evenly spaced sample per repository, and stores metadata plus transparent
heuristic classifications. It does not store full issue bodies.
"""

from __future__ import annotations

import argparse
import csv
import json
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

from story_lint import evaluate_story, extract_story_parts

REPOSITORIES = {
    "18F/cic-site": {
        "since": "2018-01-01",
        "until": "2019-12-31",
        "context": "public-sector acquisition content product",
    },
    "18F/dol-whd-14c": {
        "since": "2016-01-01",
        "until": "2018-12-31",
        "context": "public-sector certification workflow",
    },
    "mdn/sprints": {
        "since": "2019-01-01",
        "until": "2020-12-31",
        "context": "developer documentation sprint backlog",
    },
    "alphagov/govuk-infrastructure": {
        "since": "2024-01-01",
        "until": "2026-12-31",
        "context": "public infrastructure and platform backlog",
    },
}

CHECK_KEYS = [
    "role_is_specific",
    "goal_is_outcome",
    "benefit_is_explicit",
    "confirmation_present",
    "criterion_is_testable",
    "negative_or_edge_path_present",
    "nonfunctional_constraint_addressed",
    "scope_boundary_present",
    "placeholders_replaced",
    "implementation_details_stay_out",
]


def gh_api(path: str) -> dict | list:
    result = subprocess.run(
        ["gh", "api", path],
        check=True,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    return json.loads(result.stdout)


def parse_date(value: str) -> str:
    return value[:10]


def in_window(issue: dict, since: str, until: str) -> bool:
    created = parse_date(issue.get("created_at", ""))
    return since <= created <= until


def scan_repository(repo: str, since: str, until: str, max_pages: int) -> tuple[list[dict], int]:
    matches: list[dict] = []
    scanned = 0
    for page in range(1, max_pages + 1):
        issues = gh_api(f"repos/{repo}/issues?state=all&per_page=100&page={page}")
        if not issues:
            break
        scanned += len(issues)
        oldest = min((item.get("created_at", "")[:10] for item in issues), default="9999")
        for issue in issues:
            if "pull_request" in issue or not in_window(issue, since, until):
                continue
            text = issue.get("title", "") + "\n" + (issue.get("body") or "")
            if extract_story_parts(text):
                matches.append(issue)
        if oldest < since or len(issues) < 100:
            break
        time.sleep(0.15)
    return matches, scanned


def evenly_spaced(items: list[dict], size: int) -> list[dict]:
    if len(items) <= size:
        return items
    indexes = []
    for position in range(size):
        index = round(position * (len(items) - 1) / (size - 1))
        if index not in indexes:
            indexes.append(index)
    return [items[index] for index in indexes]


def classify_issue(repo: str, context: str, issue: dict) -> dict:
    title = issue.get("title", "").replace("\n", " ").strip()
    text = title + "\n" + (issue.get("body") or "")
    result = evaluate_story(text)
    row = {
        "repo": repo,
        "source_context": context,
        "issue_number": issue.get("number", ""),
        "title": title,
        "url": issue.get("html_url", ""),
        "state": issue.get("state", ""),
        "created_at": issue.get("created_at", ""),
        "closed_at": issue.get("closed_at") or "",
        "comments_count": issue.get("comments", 0),
        "labels": "|".join(label.get("name", "") for label in issue.get("labels", [])),
        "role": result.story.role if result.story else "",
        "story_score": result.score,
        "implementation_in_statement": not result.checks["implementation_details_stay_out"],
    }
    row.update(result.checks)
    return row


def field_rates(rows: list[dict]) -> dict[str, float]:
    if not rows:
        return {key: 0 for key in CHECK_KEYS}
    return {key: round(sum(bool(row[key]) for row in rows) / len(rows), 3) for key in CHECK_KEYS}


def summarize(rows: list[dict], windows: dict[str, dict[str, str]]) -> dict:
    rates = field_rates(rows)
    summary = {
        "extracted_at": datetime.now(timezone.utc).date().isoformat(),
        "sample_size": len(rows),
        "method_note": "Fixed public GitHub repositories and creation windows. Rows are evenly spaced matches after scanning repository issues newest-first. Field booleans are transparent heuristics, not human truth labels.",
        "field_rates": rates,
        "failure_rates": {
            "generic_or_missing_role": round(1 - rates["role_is_specific"], 3) if rows else 0,
            "implementation_or_missing_statement": round(1 - rates["implementation_details_stay_out"], 3) if rows else 0,
            "missing_acceptance_criteria": round(1 - rates["confirmation_present"], 3) if rows else 0,
            "missing_testable_criterion": round(1 - rates["criterion_is_testable"], 3) if rows else 0,
            "missing_negative_or_edge_path": round(1 - rates["negative_or_edge_path_present"], 3) if rows else 0,
            "missing_scope_boundary": round(1 - rates["scope_boundary_present"], 3) if rows else 0,
            "missing_nonfunctional_constraint": round(1 - rates["nonfunctional_constraint_addressed"], 3) if rows else 0,
        },
        "repos": {},
    }
    for repo in sorted({row["repo"] for row in rows}):
        subset = [row for row in rows if row["repo"] == repo]
        summary["repos"][repo] = {
            "count": len(subset),
            "window": {"since": windows[repo]["since"], "until": windows[repo]["until"]},
            "context": windows[repo]["context"],
            "field_rates": field_rates(subset),
            "median_story_score": sorted(row["story_score"] for row in subset)[len(subset) // 2] if subset else 0,
        }
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Collect the public user-story dataset.")
    parser.add_argument("--sample-per-repo", type=int, default=10)
    parser.add_argument("--max-pages", type=int, default=80)
    parser.add_argument("--output-dir", type=Path, default=Path("dataset"))
    args = parser.parse_args()

    rows: list[dict] = []
    scan_stats: dict[str, dict[str, int]] = {}
    for repo, config in REPOSITORIES.items():
        matches, scanned = scan_repository(repo, config["since"], config["until"], args.max_pages)
        selected = evenly_spaced(matches, args.sample_per_repo)
        scan_stats[repo] = {"scanned_issues": scanned, "matching_issues": len(matches), "selected": len(selected)}
        rows.extend(classify_issue(repo, config["context"], issue) for issue in selected)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "repo",
        "source_context",
        "issue_number",
        "title",
        "url",
        "state",
        "created_at",
        "closed_at",
        "comments_count",
        "labels",
        "role",
        "story_score",
        *CHECK_KEYS,
        "implementation_in_statement",
    ]
    dataset_path = args.output_dir / "public-user-stories.csv"
    with dataset_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    summary = summarize(rows, REPOSITORIES)
    summary["scan_stats"] = scan_stats
    summary_path = args.output_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {len(rows)} rows to {dataset_path}")
    print(f"wrote summary to {summary_path}")
    for repo, stats in scan_stats.items():
        print(f"{repo}: scanned={stats['scanned_issues']} matches={stats['matching_issues']} selected={stats['selected']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
