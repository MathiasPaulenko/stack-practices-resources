#!/usr/bin/env python3
"""Create an isolated lab copy with two golden labels flipped for the CI-gate capture."""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MARKER = ".prompt-lab-ci-sabotage"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", help="empty directory or a directory previously created by this script")
    args = parser.parse_args()
    target = Path(args.target).resolve()

    if target.exists() and any(target.iterdir()) and not (target / MARKER).exists():
        raise SystemExit(f"refusing to overwrite non-sabotage directory: {target}")
    if target.exists():
        shutil.rmtree(target)

    (target / "data").mkdir(parents=True)
    (target / "cache").mkdir(parents=True)
    shutil.copy2(ROOT / "prompt_lab.py", target / "prompt_lab.py")
    shutil.copy2(ROOT / "cache" / "responses.json", target / "cache" / "responses.json")

    cases_path = ROOT / "data" / "cases.json"
    cases = json.loads(cases_path.read_text(encoding="utf-8"))
    replacements = {"cls-01": "BILLING", "cls-02": "BILLING"}
    for case in cases["tasks"]["classification"]:
        if case["id"] in replacements:
            case["expected"] = replacements[case["id"]]
    (target / "data" / "cases.json").write_text(
        json.dumps(cases, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    (target / MARKER).write_text("sabotaged golden labels: cls-01, cls-02\n", encoding="utf-8")
    print(f"prepared sabotage copy at {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
