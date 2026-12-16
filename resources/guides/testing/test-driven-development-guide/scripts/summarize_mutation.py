"""Summarize the Stryker mutation report without copying volatile timings."""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
REPORT = DATA / "stryker-report.json"
OUT = DATA / "mutation-summary.json"

SURVIVOR_INTERPRETATIONS = {
    "item.unitPriceCents <= 0": "The tests never say whether a zero-price line item is valid. Stryker is exposing an unspecified business rule, not proving the implementation wrong.",
    "item.quantity <= 0": "The tests never say whether a zero-quantity line item is valid. That is another business-rule decision missing from the test list.",
}


def line_slice(source: str, location: dict) -> str:
    lines = source.splitlines()
    start = location["start"]
    end = location["end"]
    if start["line"] == end["line"]:
        return lines[start["line"] - 1][start["column"] - 1 : end["column"] - 1]
    return lines[start["line"] - 1].strip()


def main() -> int:
    report = json.loads(REPORT.read_text(encoding="utf-8"))
    file_report = report["files"]["orderPricing.js"]
    mutants = file_report["mutants"]
    counts = Counter(mutant["status"] for mutant in mutants)
    killed = counts.get("Killed", 0) + counts.get("Timeout", 0)
    survived = counts.get("Survived", 0)
    total = len(mutants)
    detected = killed + survived
    score = round((killed / detected) * 100, 2) if detected else 0.0

    by_mutator = defaultdict(lambda: {"killed": 0, "survived": 0, "total": 0})
    for mutant in mutants:
        row = by_mutator[mutant["mutatorName"]]
        row["total"] += 1
        if mutant["status"] in {"Killed", "Timeout"}:
            row["killed"] += 1
        elif mutant["status"] == "Survived":
            row["survived"] += 1

    survivors = []
    for mutant in mutants:
        if mutant["status"] != "Survived":
            continue
        original = line_slice(file_report["source"], mutant["location"])
        survivors.append(
            {
                "line": mutant["location"]["start"]["line"],
                "mutator": mutant["mutatorName"],
                "original": original,
                "replacement": mutant["replacement"],
                "tests_completed": mutant["testsCompleted"],
                "interpretation": SURVIVOR_INTERPRETATIONS.get(mutant["replacement"], "Unspecified behavior exposed by the mutant."),
            }
        )

    payload = {
        "artifact": "order-pricing-mutation-summary",
        "methodology": {
            "date": "2026-12-16",
            "tool": "Stryker 10.1.1 with the Vitest runner",
            "target": "node/orderPricing.js",
            "suite": "11 Vitest behavior tests",
            "meaning": "Mutation result for one small artifact. It shows which semantic changes the suite detects; it is not evidence that TDD always produces this score.",
        },
        "totals": {
            "mutants": total,
            "killed": killed,
            "survived": survived,
            "no_coverage": counts.get("NoCoverage", 0),
            "mutation_score": score,
        },
        "survivors": survivors,
        "by_mutator": [
            {"mutator": name, **values}
            for name, values in sorted(by_mutator.items(), key=lambda item: item[0])
        ],
    }
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"mutation score {score}: {killed} killed, {survived} survived")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
