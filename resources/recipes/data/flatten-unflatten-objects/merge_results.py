"""Merge the per-runtime corpus results into one reproducible dataset."""

from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).parent
IMPLEMENTATION_ORDER = [
    "python_reference",
    "flatten_dict",
    "javascript_reference",
    "flat_js",
    "java_reference",
    "json_flattener",
]
RUNTIME_FILES = ["results-python.json", "results-javascript.json", "results-java.json"]


def main() -> None:
    partials = [json.loads((BASE_DIR / name).read_text(encoding="utf-8")) for name in RUNTIME_FILES]
    by_id: dict[str, dict] = {}

    for partial in partials:
        for case in partial["cases"]:
            merged = by_id.setdefault(case["id"], {
                "id": case["id"],
                "operation": case["operation"],
                "expected": case["expected"],
                "results": {},
            })
            if merged["operation"] != case["operation"] or merged["expected"] != case["expected"]:
                raise ValueError(f"case metadata mismatch for {case['id']}")
            merged["results"].update(case["results"])

    cases = list(by_id.values())
    missing = [
        (case["id"], name)
        for case in cases
        for name in IMPLEMENTATION_ORDER
        if name not in case["results"]
    ]
    if missing:
        raise ValueError(f"missing implementation results: {missing}")

    runtimes = {}
    for partial in partials:
        runtimes.update(partial["runtime"])

    output = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "corpus_version": json.loads((BASE_DIR / "conformance-corpus.json").read_text(encoding="utf-8"))["version"],
        "runtimes": runtimes,
        "implementations": IMPLEMENTATION_ORDER,
        "cases": [
            {
                **case,
                "results": {name: case["results"][name] for name in IMPLEMENTATION_ORDER},
            }
            for case in cases
        ],
    }

    (BASE_DIR / "results.json").write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    with (BASE_DIR / "results-summary.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["case", "expected", *IMPLEMENTATION_ORDER])
        for case in cases:
            writer.writerow([case["id"], case["expected"], *[case["results"][name]["outcome"] for name in IMPLEMENTATION_ORDER]])

    total = len(cases) * len(IMPLEMENTATION_ORDER)
    matches = sum(
        1
        for case in cases
        for name in IMPLEMENTATION_ORDER
        if case["results"][name]["match"]
    )
    print(f"merged corpus: {matches}/{total} implementation results match the contract")
    print("wrote results.json and results-summary.csv")


if __name__ == "__main__":
    main()
