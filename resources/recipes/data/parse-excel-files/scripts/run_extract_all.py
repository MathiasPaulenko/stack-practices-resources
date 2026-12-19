"""Regenerate all extraction evidence in one run.

Order: fixtures -> parser transcripts -> error transcripts -> quickstart
transcripts -> matrix. Skips the 100k-row benchmark (run_all.py handles that).
"""

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# cp1252 stdout on Windows pre-3.15 — child transcripts are unicode and get reprinted on failure
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RESULTS = ROOT / "results"

MVN_CANDIDATES = [
    Path(r"D:\Proyectos\codigo\stack-practices-web\scratch\parse-excel-files\apache-maven-3.9.16\bin\mvn"),
]


def find_mvn():
    for c in MVN_CANDIDATES:
        if c.exists():
            return str(c)
    return shutil.which("mvn")


def run(argv, out_name=None, cwd=ROOT, check=True):
    print(f"$ {' '.join(str(a) for a in argv)}", flush=True)
    proc = subprocess.run(argv, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and proc.returncode != 0:
        print(proc.stdout[-2000:])
        print(proc.stderr[-2000:], file=sys.stderr)
        raise SystemExit(f"command failed: {argv}")
    if out_name:
        text = proc.stdout
        # keep stderr notes when they carry the evidence (warnings go to stderr)
        if out_name.startswith("errors-") and proc.stderr.strip():
            text = proc.stderr.rstrip() + "\n\n" + proc.stdout
        (RESULTS / out_name).write_text(text, encoding="utf-8")
    return proc


def main():
    mvn = find_mvn()
    py = sys.executable

    run([py, str(HERE / "make_fixture.py"), "--small"])
    corrupt = RESULTS / "corrupt.xlsx"
    if not corrupt.exists():
        corrupt.write_text("this is not a zip file, it is a renamed text export")

    # parser transcripts
    run([py, str(HERE / "parse_openpyxl.py")], "extract-openpyxl-default.txt")
    run([py, str(HERE / "parse_openpyxl.py"), "--data-only"], "extract-openpyxl-dataonly.txt")
    run([py, str(HERE / "parse_pandas.py"), "--engine", "openpyxl"], "extract-pandas-default.txt")
    run([py, str(HERE / "parse_pandas.py"), "--engine", "calamine"], "extract-pandas-calamine.txt")
    run(["node", str(HERE / "parse_sheetjs.mjs")], "extract-sheetjs-default.txt")
    run(["node", str(HERE / "parse_sheetjs.mjs"), "--cellDates"], "extract-sheetjs-celldates.txt")

    sys.path.insert(0, str(HERE))
    import javaenv
    if not javaenv.java_ready():
        print("java side not built — running setup (mvn compile + classpath)")
        javaenv.setup_java()
    if javaenv.java_ready():
        run(javaenv.java_cmd("ParseExcel"), "extract-poi-raw.txt")
        run(javaenv.java_cmd("ParseExcel", "dataformatter"), "extract-poi-formatter.txt")
        run(javaenv.java_cmd("ErrorsLab"), "errors-java.txt")
        run(javaenv.java_cmd("LocaleProbe"), "locale-probe.txt")
        data_copy = ROOT / "data.xlsx"
        shutil.copy(RESULTS / "fixture.xlsx", data_copy)
        try:
            run(javaenv.java_cmd("Quickstart"), "quickstart-java.txt")
        finally:
            data_copy.unlink()
    else:
        print("WARNING: java not available, skipping Java evidence", file=sys.stderr)

    # error transcripts
    run([py, str(HERE / "errors_lab.py")], "errors-python.txt", check=False)
    run(["node", str(HERE / "errors_esm_trap.mjs")], "errors-esm-trap.txt", check=False)
    run(["node", str(HERE / "errors_lab.mjs")], "errors-javascript.txt", check=False)

    # quickstart transcripts: run each against a copy of the fixture as data.xlsx
    with tempfile.TemporaryDirectory() as tmp:
        shutil.copy(RESULTS / "fixture.xlsx", Path(tmp) / "data.xlsx")
        run([py, str(ROOT / "examples" / "quickstart.py")], "quickstart-python.txt", cwd=tmp)
        run(["node", str(ROOT / "examples" / "quickstart.mjs")], "quickstart-javascript.txt", cwd=tmp)

    run([py, str(HERE / "build_matrix.py")])
    print("all extraction evidence regenerated")


if __name__ == "__main__":
    main()
