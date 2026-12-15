"""Run the whole evidence lab and refresh the committed results directory."""

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
WORK = ROOT / "scratch" / "evidence"
RESULTS = ROOT / "results"

EXPERIMENTS = [
    ("quickstart.py", "quickstart-transcript.txt"),
    ("read_sheets.py", "read-sheets-transcript.txt"),
    ("write_report.py", "write-report-transcript.txt"),
    ("append_sheet.py", "append-sheet-transcript.txt"),
    ("stream_large.py", "stream-large-transcript.txt"),
    ("formula_cache.py", None),
    ("append_fidelity.py", None),
    ("roundtrip_types.py", None),
    ("errors_lab.py", None),
    ("security_lab.py", None),
]

ARTIFACTS = [
    "quickstart-transcript.txt",
    "quickstart-report.xlsx",
    "read-sheets-transcript.txt",
    "write-report-transcript.txt",
    "append-sheet-transcript.txt",
    "stream-large-transcript.txt",
    "append-demo.xlsx",
    "orders.xlsx",
    "sales-report.xlsx",
    "formula-cache.json",
    "formula-cache-transcript.txt",
    "formulas-no-cache.xlsx",
    "formulas-with-cache.xlsx",
    "append-fidelity.json",
    "append-fidelity-transcript.txt",
    "append-base.xlsx",
    "append-openpyxl.xlsx",
    "append-pandas.xlsx",
    "type-roundtrip.json",
    "type-roundtrip-transcript.txt",
    "type-roundtrip.xlsx",
    "errors.json",
    "errors-transcript.txt",
    "security-lab.json",
    "security-lab-transcript.txt",
    "security-openpyxl-naive.xlsx",
    "security-openpyxl-forced-string.xlsx",
    "security-xlsxwriter-default.xlsx",
    "security-xlsxwriter-safe.xlsx",
    "security-xlsxwriter-write-string.xlsx",
]


def run(script: str, cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    completed = subprocess.run(
        [sys.executable, str(SCRIPTS / script), *args],
        cwd=cwd,
        text=True,
        capture_output=True,
        check=False,
    )
    if completed.returncode != 0:
        raise RuntimeError(f"{script} failed:\n{completed.stderr}")
    return completed


def main() -> None:
    if WORK.exists():
        shutil.rmtree(WORK)
    WORK.mkdir(parents=True)
    RESULTS.mkdir(exist_ok=True)

    run("make_fixture.py", WORK, "--bench-rows", "200")
    for script, transcript_name in EXPERIMENTS:
        completed = run(script, WORK)
        if transcript_name:
            (WORK / transcript_name).write_text(completed.stdout, encoding="utf-8")

    for name in ARTIFACTS:
        source = WORK / name
        if source.exists():
            shutil.copy2(source, RESULTS / name)

    run("run_benchmarks.py", ROOT)
    run("make_charts.py", ROOT)
    run("benchmark_series.py", ROOT)
    run("make_series_chart.py", SCRIPTS)
    render = run("render_workbooks.py", ROOT)
    print(render.stdout, end="")
    print(f"refreshed evidence in {RESULTS}")


if __name__ == "__main__":
    main()
