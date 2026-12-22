"""Extract small CSV excerpts from frozen W3C fixtures used in the recipe."""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))

from table_scraper import extract_table, write_csv

FIXTURES = ROOT / "fixtures"

CASES = [
    {
        "fixture": "w3c-irregular.html",
        "table_index": 1,
        "output": "w3c-poster-excerpt.csv",
    },
    {
        "fixture": "w3c-multi-level.html",
        "table_index": 1,
        "output": "w3c-accommodation-excerpt.csv",
    },
]


def main() -> None:
    for case in CASES:
        result = extract_table(
            (FIXTURES / case["fixture"]).read_bytes(),
            table_index=case["table_index"],
            parser="lxml",
        )
        write_csv(result.records, HERE / case["output"], encoding="utf-8")
        print(f"{case['output']}: {len(result.records)} rows x {result.width} columns")


if __name__ == "__main__":
    main()
