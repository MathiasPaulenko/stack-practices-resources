"""Combine the per-stack harness outputs into one verified transcript."""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

STACKS = ["python", "node", "java"]
CASE_ORDER = [
    "classic_injection",
    "legitimate_apostrophe",
    "order_by_allowlist",
    "sort_direction_allowlist",
    "like_wildcards",
    "orm_raw_escape_hatch",
    "second_order_injection",
]


def load_payloads(results_dir):
    payloads = {}
    for stack in STACKS:
        path = results_dir / f"{stack}.json"
        if not path.exists():
            raise SystemExit(f"Missing {path}; run the {stack} runner first")
        payloads[stack] = json.loads(path.read_text(encoding="utf-8"))
    return payloads


def validate(payloads):
    problems = []
    versions = {payload["database_version"] for payload in payloads.values()}
    if len(versions) != 1:
        problems.append("the runners did not use the same database version")

    for stack, payload in payloads.items():
        case_ids = [item["case"] for item in payload["cases"]]
        if case_ids != CASE_ORDER:
            problems.append(f"{stack} cases differ: {case_ids}")
        if not payload.get("all_passed"):
            problems.append(f"{stack} has failing cases")

    if problems:
        raise SystemExit("Cannot aggregate inconsistent results: " + "; ".join(problems))


def build_matrix(payloads):
    matrix = []
    for index, case_id in enumerate(CASE_ORDER):
        row = {"case": case_id}
        for stack in STACKS:
            item = payloads[stack]["cases"][index]
            row["input"] = item["input"]
            row[f"{stack}_unprotected"] = item["unprotected_outcome"]
            row[f"{stack}_protected"] = item["protected_outcome"]
            row[f"{stack}_passed"] = item["passed"]
            row[f"{stack}_details"] = item["details"]
        matrix.append(row)
    return matrix


def write_transcript(results_dir, payloads, generated_at):
    database_version = next(iter(payloads.values()))["database_version"]
    lines = [
        "# SQL injection prevention harness transcript",
        "",
        f"Generated: {generated_at}",
        f"Database: {database_version}",
        "Drivers: " + "; ".join(f"{stack} = {payloads[stack]['driver']}" for stack in STACKS),
        "",
        "Every runner resets its own schema, seeds the same five users, and executes the same seven cases.",
        "The ORDER BY cases verify rejection before execution; they do not run destructive payloads.",
        "",
    ]

    for case_id in CASE_ORDER:
        lines.append(f"## `{case_id}`")
        lines.append("")
        lines.append("| Stack | Input | Without the guard | With the guard | Result |")
        lines.append("| --- | --- | --- | --- | --- |")
        index = CASE_ORDER.index(case_id)
        for stack in STACKS:
            item = payloads[stack]["cases"][index]
            result = "PASS" if item["passed"] else "FAIL"
            input_value = item["input"].replace("|", "\\|")
            lines.append(
                f"| {stack} | `{input_value}` | {item['unprotected_outcome']} | "
                f"{item['protected_outcome']} | {result} |"
            )
        details = payloads["python"]["cases"][index]["details"]
        lines.extend(["", details, ""])

    path = results_dir / "transcript.md"
    path.write_text("\n".join(lines), encoding="utf-8")


def main():
    results_dir = Path(sys.argv[1] if len(sys.argv) > 1 else "/results")
    payloads = load_payloads(results_dir)
    validate(payloads)

    generated_at = datetime.now(timezone.utc).isoformat()
    combined = {
        "generated_at": generated_at,
        "database_version": next(iter(payloads.values()))["database_version"],
        "drivers": {stack: payloads[stack]["driver"] for stack in STACKS},
        "stack_verified_at": {stack: payloads[stack]["verified_at"] for stack in STACKS},
        "matrix": build_matrix(payloads),
        "all_passed": True,
    }

    (results_dir / "cross-stack-results.json").write_text(
        json.dumps(combined, indent=2) + "\n",
        encoding="utf-8",
    )
    write_transcript(results_dir, payloads, generated_at)
    print("PASS cross-stack harness: results/cross-stack-results.json and results/transcript.md")


if __name__ == "__main__":
    main()
