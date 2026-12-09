"""Reproduces the constrained-heap evidence in results/java-lowmem.json.

Runs the three Java implementations with -Xmx512m over the full 500K-row
fixture. This is the operational proof behind the recipe: streaming CSV and
SXSSF fit in a small container, XSSF does not.
"""

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_benchmarks import FIXTURE, ROOT, TMP, compile_java, find_java_tool, run_one

XMX = "-Xmx512m"
MODES = [("csv-stream", "csv"), ("sxssf-stream", "xlsx"), ("xssf-memory", "xlsx")]


def main() -> None:
    if not FIXTURE.exists():
        raise SystemExit("fixture missing — run scripts/make_fixture.py --rows 500000 first")
    compile_java()
    java = find_java_tool("java")
    cp = f"{ROOT / 'java' / 'classes'};" + ";".join(
        str(p) for p in sorted((ROOT / "java" / "lib").glob("*.jar")))
    results = []
    for mode, fmt in MODES:
        out_file = TMP / f"java_{mode}-xmx512m.{fmt}"
        cmd = [java, XMX, "-cp", cp, "ExportBench", mode, str(FIXTURE), "500000", str(out_file)]
        label = f"java/{mode}-xmx512m"
        print(f"running {label} ...", flush=True)
        record = run_one(label, cmd, 500_000, out_file)
        print(f"  wall={record['wall_seconds']}s rc={record['returncode']}", flush=True)
        results.append(record)
    dest = ROOT / "results" / "java-lowmem.json"
    dest.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"wrote {dest}")


if __name__ == "__main__":
    main()
