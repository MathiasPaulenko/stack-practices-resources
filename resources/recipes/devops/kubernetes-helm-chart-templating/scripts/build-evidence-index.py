#!/usr/bin/env python3
"""Generate the Markdown index for the Helm render matrix evidence."""

from __future__ import annotations

import csv
from pathlib import Path


def link(label: str, path: str) -> str:
    return f"[{label}]({path})"


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    evidence = root / "evidence"
    rows = list(csv.DictReader((evidence / "render-matrix.csv").open(encoding="utf-8", newline="")))
    scenarios: list[str] = []
    for row in rows:
        if row["scenario"] not in scenarios:
            scenarios.append(row["scenario"])

    missing: list[str] = []
    lines = [
        "# Render matrix evidence index",
        "",
        "Generated from `render-matrix.csv` by `scripts/build-evidence-index.py`.",
        "",
        "`out` is stdout and `err` is stderr. Empty files are intentional when Helm produced no output on that stream. The diff compares raw Helm 3 stdout with raw Helm 4 stdout; the normalized hashes in the CSV ignore blank lines.",
        "",
        "| Scenario | Helm 3 | Helm 4 | Stdout diff |",
        "|---|---|---|---|",
    ]

    for scenario in scenarios:
        artifacts = {
            "h3o": f"{scenario}-helm3-stdout.txt",
            "h3e": f"{scenario}-helm3-stderr.txt",
            "h4o": f"{scenario}-helm4-stdout.txt",
            "h4e": f"{scenario}-helm4-stderr.txt",
            "diff": f"diff-{scenario}-helm3-helm4.txt",
        }
        for filename in artifacts.values():
            if not (evidence / filename).is_file():
                missing.append(filename)
        lines.append(
            f"| `{scenario}` | "
            f"{link('out', artifacts['h3o'])} / {link('err', artifacts['h3e'])} | "
            f"{link('out', artifacts['h4o'])} / {link('err', artifacts['h4e'])} | "
            f"{link('diff', artifacts['diff'])} |"
        )

    lines += [
        "",
        "## Run-level artifacts",
        "",
        f"- {link('render-matrix.csv', 'render-matrix.csv')} — commands, exit codes, file names, hashes, and error excerpts.",
        f"- {link('environment.txt', 'environment.txt')} — date, platform, Python version, and exact Helm versions.",
        f"- {link('lint-helm3.txt', 'lint-helm3.txt')} and {link('lint-helm4.txt', 'lint-helm4.txt')} — lint output for the unchanged chart.",
        f"- {link('helm-multidoc-values-render-diff.svg', 'helm-multidoc-values-render-diff.svg')} — desktop visualization of the multi-document values difference.",
        f"- {link('helm-multidoc-values-render-diff-mobile.svg', 'helm-multidoc-values-render-diff-mobile.svg')} — mobile visualization of the same recorded result.",
        "",
        "The Spanish SVG variants use the `.es.svg` suffix. Regenerate the graphics with `python scripts/build-evidence-graphics.py` after rerunning the matrix.",
        "",
    ]

    if missing:
        raise FileNotFoundError("Missing evidence files: " + ", ".join(missing))

    (evidence / "README.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print("Wrote evidence/README.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
