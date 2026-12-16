#!/usr/bin/env python3
"""Render the BOM fixture as a DAG diagram with d2.

The edges come from BOM_ROWS in run_harness.py, the same rows the harness
inserts into every engine. The thesis of the diagram: PART-X has two parents,
and that convergence is why aggregation has to happen after the explosion.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

from run_harness import BOM_ROWS

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
RESULTS.mkdir(exist_ok=True)

D2_CANDIDATES = [
    shutil.which("d2"),
    Path.home() / "AppData/Local/Programs/d2/d2.exe",
]


def find_d2() -> str:
    for candidate in D2_CANDIDATES:
        if candidate and Path(candidate).exists():
            return str(candidate)
    raise RuntimeError("d2 CLI not found; install d2 or put it on PATH")


def build_d2(lang: str) -> str:
    nodes = sorted({assembly for _, assembly, _, _ in BOM_ROWS} | {component for _, _, component, _ in BOM_ROWS})
    parents = Counter(component for _, _, component, _ in BOM_ROWS)
    lines = [
        "# Thesis: PART-X is reachable through two assemblies; the converging arrows",
        "# are the structural reason quantities must be aggregated after the explosion.",
        "# Generated from BOM_ROWS in run_harness.py - do not edit by hand.",
        "direction: down",
        "",
    ]
    for node in nodes:
        if parents[node] > 1:
            shared_label = "compartido: {n} padres" if lang == "es" else "shared: {n} parents"
            label = shared_label.format(n=parents[node])
            lines.append(f'{node}: "{node} ({label})" {{')
            lines.append('  style.fill: "#dbeafe"')
            lines.append('  style.stroke: "#2563eb"')
            lines.append('  style.stroke-width: 3')
            lines.append('  style.font-color: "#172033"')
            lines.append('  style.bold: true')
            lines.append('}')
        else:
            lines.append(f'{node}: "{node}" {{')
            lines.append('  style.fill: "#f6f8fb"')
            lines.append('  style.stroke: "#5d6b82"')
            lines.append('  style.font-color: "#172033"')
            lines.append('}')
    lines.append("")
    for _, assembly, component, quantity in BOM_ROWS:
        emphasis = "style.stroke-width: 3" if parents[component] > 1 else "style.stroke-width: 1"
        lines.append(f"{assembly} -> {component}: x{quantity} {{")
        lines.append(f"  {emphasis}")
        lines.append("}")
    return "\n".join(lines) + "\n"


def main() -> int:
    d2 = find_d2()
    for lang, suffix in [("en", ""), ("es", ".es")]:
        source = build_d2(lang)
        d2_path = ROOT / f"sql-cte-bom-dag{suffix}.d2"
        d2_path.write_text(source, encoding="utf-8")
        svg_path = RESULTS / f"sql-cte-bom-dag{suffix}.svg"
        subprocess.run([d2, str(d2_path), str(svg_path), "--theme", "0"], check=True)
        print(f"wrote {svg_path} ({svg_path.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
