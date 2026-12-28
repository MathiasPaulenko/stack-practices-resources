"""Re-run both labs end to end and check every result.

Usage: python verify.py

Exits 0 when the change-cost matrix passes all 18 cells and the CI detection
matrix matches all 18 expectations. Harness outputs land in change-lab/outputs
and ci-lab/outputs, overwriting the committed transcripts — that is intended:
the transcripts are evidence and should reflect the current toolchain.
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent

steps = [
    ("change-lab", ROOT / "change-lab" / "harness" / "run_change_lab.py"),
    ("ci-lab", ROOT / "ci-lab" / "harness" / "run_ci_lab.py"),
]

failed = False
for name, script in steps:
    proc = subprocess.run(
        [sys.executable, str(script)],
        cwd=script.parent,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    tail = (proc.stdout or "").strip().splitlines()[-1] if proc.stdout else "(no output)"
    status = "ok" if proc.returncode == 0 else "FAILED"
    print(f"{name}: {status} — {tail}")
    if proc.returncode != 0:
        failed = True
        print((proc.stdout or "")[-2000:])
        print((proc.stderr or "")[-1000:])

sys.exit(1 if failed else 0)
