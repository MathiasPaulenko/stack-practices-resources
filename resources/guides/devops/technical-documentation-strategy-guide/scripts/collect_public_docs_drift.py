#!/usr/bin/env python3
"""Collect a reproducible documentation-drift snapshot from public GitHub repos.

Requires either GITHUB_TOKEN or an authenticated GitHub CLI (`gh auth login`).
The collector intentionally uses the REST API instead of cloning large repositories.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from docs_drift_audit import (  # noqa: E402
    codeowners_for_path,
    is_documentation_path,
    is_release_note_path,
    is_source_path,
    owners_file_for_path,
    parse_codeowners,
)

API = "https://api.github.com"
USER_AGENT = "stackpractices-docs-drift-collector"


def even_sample(values: list[str], size: int) -> list[str]:
    if len(values) <= size:
        return list(values)
    if size <= 1:
        return values[:size]
    indexes = sorted({round(index * (len(values) - 1) / (size - 1)) for index in range(size)})
    return [values[index] for index in indexes]


def github_token() -> str:
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        return token
    result = subprocess.run(
        ["gh", "auth", "token"],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    return result.stdout.strip()


class GitHubClient:
    def __init__(self, token: str):
        self.token = token

    def get(self, path: str, params: dict[str, object] | None = None):
        query = f"?{urllib.parse.urlencode(params)}" if params else ""
        url = path if path.startswith("https://") else f"{API}{path}{query}"
        if path.startswith("https://") and params:
            url = f"{path}{query}"
        request = urllib.request.Request(
            url,
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {self.token}",
                "User-Agent": USER_AGENT,
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=45) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            body = error.read().decode("utf-8", errors="replace")[:500]
            raise RuntimeError(f"GitHub API {error.code} for {url}: {body}") from error

    def file_text(self, repo: str, branch: str, path: str) -> str | None:
        """Read a small public file without spending REST API rate budget."""
        encoded_branch = urllib.parse.quote(branch, safe="")
        encoded_path = urllib.parse.quote(path)
        url = f"https://raw.githubusercontent.com/{repo}/{encoded_branch}/{encoded_path}"
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return response.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as error:
            if error.code == 404:
                return None
            raise RuntimeError(f"raw GitHub {error.code} for {url}") from error


def write_csv(path: Path, rows: list[dict], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def read_manifest(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def median(values: list[int]) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    midpoint = len(ordered) // 2
    if len(ordered) % 2:
        return float(ordered[midpoint])
    return (ordered[midpoint - 1] + ordered[midpoint]) / 2


def pct(part: int, total: int) -> float:
    return round((part / total) * 100, 1) if total else 0.0


def is_decision_record_path(path: str) -> bool:
    lowered = path.lower()
    parts = lowered.split("/")
    return any(part in {"adr", "adrs", "beps", "decisions", "decision-records"} for part in parts) or "architecture-decision" in lowered


def is_api_contract_path(path: str) -> bool:
    lowered = path.lower()
    basename = lowered.rsplit("/", 1)[-1]
    if not lowered.endswith((".yaml", ".yml", ".json")):
        return False
    return basename.startswith(("openapi.", "swagger.")) or "/openapi" in lowered or "openapi-spec" in lowered


def control_summary(paths: list[str], workflow_texts: list[str]) -> dict[str, int]:
    lower_paths = [path.lower() for path in paths]
    basenames = [path.rsplit("/", 1)[-1] for path in lower_paths]
    workflow_blob = "\n".join(workflow_texts).lower()
    docs_ci_terms = ["markdownlint", "vale", "lychee", "linkcheck", "link-check", "mkdocs", "docusaurus", "techdocs"]
    return {
        "readme_present": int(any("/" not in path and basename.startswith("readme") for path in lower_paths for basename in [path.rsplit("/", 1)[-1]])),
        "decision_records_present": int(any(is_decision_record_path(path) for path in lower_paths)),
        "runbook_present": int(any("runbook" in basename for basename in basenames)),
        "ownership_control_present": int(any(path.endswith("codeowners") or path.endswith("/owners") or path == "owners" for path in lower_paths)),
        "docs_ci_present": int(any(term in workflow_blob for term in docs_ci_terms)),
        "api_contract_present": int(any(is_api_contract_path(path) for path in lower_paths)),
    }


def fetch_pull_files(client: GitHubClient, repo: str, number: int) -> list[dict]:
    files: list[dict] = []
    for page in range(1, 4):
        batch = client.get(f"/repos/{repo}/pulls/{number}/files", {"per_page": 100, "page": page})
        files.extend(batch)
        if len(batch) < 100:
            break
    return files


def fetch_latest_commit(client: GitHubClient, repo: str, branch: str, path: str) -> str | None:
    rows = client.get(f"/repos/{repo}/commits", {"path": path, "sha": branch, "per_page": 1})
    if not rows:
        return None
    return rows[0]["commit"]["committer"]["date"]


def collect_repo(client: GitHubClient, entry: dict[str, str], since_date: str, pr_target: int, candidate_limit: int, doc_sample_size: int, as_of: datetime) -> tuple[dict, list[dict], list[dict], dict]:
    requested_repo = entry["repo"]
    metadata = client.get(f"/repos/{requested_repo}")
    repo = metadata["full_name"]
    branch = metadata["default_branch"]
    tree = client.get(f"/repos/{repo}/git/trees/{urllib.parse.quote(branch, safe='')}", {"recursive": 1})
    paths = sorted(item["path"] for item in tree.get("tree", []) if item.get("type") == "blob")
    docs_paths = sorted(path for path in paths if is_documentation_path(path))
    maintained_docs_paths = sorted(path for path in docs_paths if not is_release_note_path(path))

    codeowners_text = None
    for candidate in [".github/CODEOWNERS", "CODEOWNERS", "docs/CODEOWNERS"]:
        codeowners_text = client.file_text(repo, branch, candidate)
        if codeowners_text is not None:
            break
    codeowners_rules = parse_codeowners(codeowners_text or "")
    owners_paths = {path for path in paths if path.rsplit("/", 1)[-1] == "OWNERS"}

    ownership_rows = []
    for path in maintained_docs_paths:
        owners = codeowners_for_path(path, codeowners_rules)
        owners_file = owners_file_for_path(path, owners_paths)
        ownership_rows.append((path, bool(owners or owners_file)))
    owned_count = sum(1 for _, owned in ownership_rows if owned)

    query = urllib.parse.quote(f"repo:{repo} is:pr is:merged merged:>={since_date}")
    search = client.get(f"/search/issues?q={query}&sort=created&order=desc&per_page={candidate_limit}")
    candidates = search.get("items", [])
    pull_payloads: dict[int, list[dict]] = {}
    with ThreadPoolExecutor(max_workers=5) as pool:
        futures = {pool.submit(fetch_pull_files, client, repo, int(item["number"])): item for item in candidates}
        for future in as_completed(futures):
            item = futures[future]
            pull_payloads[int(item["number"])] = future.result()

    pr_rows: list[dict] = []
    meaningful_count = 0
    for item in candidates:
        number = int(item["number"])
        files = pull_payloads[number]
        filenames = [file["filename"] for file in files]
        touches_code = any(is_source_path(path) for path in filenames)
        documentation_filenames = [path for path in filenames if is_documentation_path(path)]
        nonrelease_doc_filenames = [path for path in documentation_filenames if not is_release_note_path(path)]
        touches_docs = bool(documentation_filenames)
        touches_nonrelease_docs = bool(nonrelease_doc_filenames)
        included = touches_code and meaningful_count < pr_target
        if touches_code:
            meaningful_count += 1
        pr_rows.append(
            {
                "repo": repo,
                "pr": number,
                "merged_at": item.get("closed_at", ""),
                "files_seen": len(files),
                "touches_code": int(touches_code),
                "touches_docs": int(touches_docs),
                "touches_nonrelease_docs": int(touches_nonrelease_docs),
                "documentation_files": ";".join(documentation_filenames),
                "included_in_rate": int(included),
                "url": item.get("html_url", ""),
            }
        )
        if meaningful_count >= pr_target:
            remaining = candidates[len(pr_rows) :]
            for extra in remaining:
                pr_rows.append(
                    {
                        "repo": repo,
                        "pr": int(extra["number"]),
                        "merged_at": extra.get("closed_at", ""),
                        "files_seen": "",
                        "touches_code": "",
                        "touches_docs": "",
                        "touches_nonrelease_docs": "",
                        "documentation_files": "",
                        "included_in_rate": 0,
                        "url": extra.get("html_url", ""),
                    }
                )
            break

    included_rows = [row for row in pr_rows if row["included_in_rate"] == 1]
    code_with_docs = sum(int(row["touches_docs"]) for row in included_rows)
    code_with_nonrelease_docs = sum(int(row["touches_nonrelease_docs"]) for row in included_rows)

    doc_sample = even_sample(maintained_docs_paths, doc_sample_size)
    latest_dates: dict[str, str | None] = {}
    with ThreadPoolExecutor(max_workers=5) as pool:
        futures = {pool.submit(fetch_latest_commit, client, repo, branch, path): path for path in doc_sample}
        for future in as_completed(futures):
            path = futures[future]
            latest_dates[path] = future.result()

    inventory_rows: list[dict] = []
    ownership_by_path = dict(ownership_rows)
    for path in doc_sample:
        last_commit = latest_dates[path]
        age_days = ""
        stale_180 = ""
        stale_365 = ""
        if last_commit:
            committed = datetime.fromisoformat(last_commit.replace("Z", "+00:00")).date()
            age = (as_of.date() - committed).days
            age_days = age
            stale_180 = int(age >= 180)
            stale_365 = int(age >= 365)
        inventory_rows.append(
            {
                "repo": repo,
                "path": path,
                "owned": int(ownership_by_path.get(path, False)),
                "last_commit": last_commit or "",
                "age_days": age_days,
                "stale_180": stale_180,
                "stale_365": stale_365,
            }
        )

    ages = [int(row["age_days"]) for row in inventory_rows if row["age_days"] != ""]
    stale180_count = sum(int(row["stale_180"]) for row in inventory_rows if row["stale_180"] != "")
    stale365_count = sum(int(row["stale_365"]) for row in inventory_rows if row["stale_365"] != "")

    all_workflow_paths = [path for path in paths if path.lower().startswith(".github/workflows/") and path.lower().endswith((".yml", ".yaml"))]
    priority_terms = ("doc", "markdown", "link", "spell", "vale")
    workflow_paths = sorted(all_workflow_paths, key=lambda path: (not any(term in path.lower() for term in priority_terms), path.lower()))[:40]
    workflow_texts = []
    with ThreadPoolExecutor(max_workers=5) as pool:
        futures = {pool.submit(client.file_text, repo, branch, path): path for path in workflow_paths}
        for future in as_completed(futures):
            content = future.result()
            if content:
                workflow_texts.append(content)
    controls = control_summary(paths, workflow_texts)

    summary = {
        "repo": repo,
        "requested_repo": requested_repo,
        "archetype": entry["archetype"],
        "default_branch": branch,
        "tree_truncated": int(bool(tree.get("truncated"))),
        "docs_files": len(maintained_docs_paths),
        "all_docs_files": len(docs_paths),
        "release_note_files": len(docs_paths) - len(maintained_docs_paths),
        "ownership_rate": pct(owned_count, len(maintained_docs_paths)),
        "prs_examined": len([row for row in pr_rows if row["files_seen"] != ""]),
        "code_prs_sampled": len(included_rows),
        "code_prs_with_docs": code_with_docs,
        "cochange_rate": pct(code_with_docs, len(included_rows)),
        "code_prs_with_nonrelease_docs": code_with_nonrelease_docs,
        "nonrelease_cochange_rate": pct(code_with_nonrelease_docs, len(included_rows)),
        "docs_age_sample_size": len(ages),
        "median_doc_age_days": median(ages),
        "stale_180_rate": pct(stale180_count, len(ages)),
        "stale_365_rate": pct(stale365_count, len(ages)),
        **controls,
    }
    repo_debug = {
        "total_merged_prs_in_window": search.get("total_count", 0),
        "candidate_prs_returned": len(candidates),
        "meaningful_code_prs_seen": meaningful_count,
        "workflow_files_inspected": len(workflow_texts),
    }
    return summary, pr_rows, inventory_rows, repo_debug


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Collect public GitHub documentation-drift data.")
    parser.add_argument("--manifest", type=Path, default=ROOT / "data" / "public-repos.csv")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "data")
    parser.add_argument("--since-days", type=int, default=90)
    parser.add_argument("--prs-per-repo", type=int, default=35)
    parser.add_argument("--candidate-limit", type=int, default=60)
    parser.add_argument("--docs-per-repo", type=int, default=30)
    parser.add_argument("--as-of", help="ISO timestamp for reproducible age calculations; default is current UTC time")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    as_of = datetime.fromisoformat(args.as_of.replace("Z", "+00:00")).astimezone(timezone.utc) if args.as_of else datetime.now(timezone.utc).replace(microsecond=0)
    since_date = datetime.fromtimestamp(as_of.timestamp() - args.since_days * 86400, tz=timezone.utc).date().isoformat()
    entries = read_manifest(args.manifest)
    client = GitHubClient(github_token())

    summaries: list[dict] = []
    all_pr_rows: list[dict] = []
    all_inventory_rows: list[dict] = []
    debug_rows: list[dict] = []
    started = time.monotonic()

    def collect_one(entry: dict[str, str]):
        return collect_repo(
            client,
            entry,
            since_date,
            args.prs_per_repo,
            args.candidate_limit,
            args.docs_per_repo,
            as_of,
        )

    collected: dict[str, tuple[dict, list[dict], list[dict], dict]] = {}
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = {pool.submit(collect_one, entry): entry for entry in entries}
        for future in as_completed(futures):
            entry = futures[future]
            summary, pr_rows, inventory_rows, debug = future.result()
            collected[entry["repo"]] = (summary, pr_rows, inventory_rows, debug)
            print(f"collected {summary['repo']}", flush=True)

    for entry in entries:
        summary, pr_rows, inventory_rows, debug = collected[entry["repo"]]
        summaries.append(summary)
        all_pr_rows.extend(pr_rows)
        all_inventory_rows.extend(inventory_rows)
        debug_rows.append({"repo": summary["repo"], **debug})

    output = args.output_dir
    write_csv(
        output / "docs-drift-summary.csv",
        summaries,
        [
            "repo",
            "requested_repo",
            "archetype",
            "default_branch",
            "tree_truncated",
            "docs_files",
            "all_docs_files",
            "release_note_files",
            "ownership_rate",
            "prs_examined",
            "code_prs_sampled",
            "code_prs_with_docs",
            "cochange_rate",
            "code_prs_with_nonrelease_docs",
            "nonrelease_cochange_rate",
            "docs_age_sample_size",
            "median_doc_age_days",
            "stale_180_rate",
            "stale_365_rate",
            "readme_present",
            "decision_records_present",
            "runbook_present",
            "ownership_control_present",
            "docs_ci_present",
            "api_contract_present",
        ],
    )
    write_csv(
        output / "docs-drift-prs.csv",
        all_pr_rows,
        ["repo", "pr", "merged_at", "files_seen", "touches_code", "touches_docs", "touches_nonrelease_docs", "documentation_files", "included_in_rate", "url"],
    )
    write_csv(
        output / "docs-drift-inventory-sample.csv",
        all_inventory_rows,
        ["repo", "path", "owned", "last_commit", "age_days", "stale_180", "stale_365"],
    )
    write_csv(
        output / "docs-drift-collection-debug.csv",
        debug_rows,
        ["repo", "total_merged_prs_in_window", "candidate_prs_returned", "meaningful_code_prs_seen", "workflow_files_inspected"],
    )
    methodology = {
        "methodology": {
            "measuredAt": as_of.isoformat().replace("+00:00", "Z"),
            "prWindowStart": since_date,
            "prWindowDays": args.since_days,
            "prsPerRepoTarget": args.prs_per_repo,
            "candidateLimitPerRepo": args.candidate_limit,
            "candidateSort": "created descending; creation time is immutable, unlike update time",
            "docsPerRepoAgeSample": args.docs_per_repo,
            "source": "GitHub REST API, repository default branches",
            "documentationFileRule": "README/runbook files plus Markdown, MDX, RST, and TXT files under docs/ or documentation/; hidden, vendor, fixture, changelog, contribution meta-files, and requirements/constraints manifests excluded",
            "releaseNoteRule": "documentation paths named release-notes or located under a releases/release-notes directory are counted separately in PR co-change and excluded from ownership, age, and staleness inventory because version notes are mostly append-only historical records",
            "codePrRule": "merged pull requests containing at least one source file with a programming-language extension; dependency-only and lockfile-only PRs are outside the denominator",
            "ownershipRule": "last matching CODEOWNERS rule, or an OWNERS file in the file's directory or an ancestor",
            "caveats": [
                "PR co-change is a proxy, not proof that the correct document was updated; the non-release rate is closer to narrative/reference maintenance but still does not verify semantic accuracy.",
                "Release-note detection is path-based; project-specific note layouts can be missed, and narrative files under release-like paths can be misclassified.",
                "The age sample is deterministic but not a census; it excludes detected release notes but can still mix conceptual and operational documents with different freshness expectations.",
                "In multilingual documentation repositories, translated copies count as separate files, so inventory size and age sampling can overweight translation activity.",
                "The eight repositories were selected manually to contrast shapes and are not a representative sample of open source.",
                "Low in-repo documentation counts can mean split documentation repositories, not absent documentation.",
                "Docs CI detection is lexical and can miss custom workflows or produce false positives.",
                "A rerun with the same timestamp preserves window and age arithmetic, but inspects the default branches as they exist then; committed CSVs are the frozen snapshot.",
            ],
        },
        "collectionDebug": debug_rows,
    }
    (output / "docs-drift-methodology.json").write_text(json.dumps(methodology, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"collected {len(summaries)} repositories in {time.monotonic() - started:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
