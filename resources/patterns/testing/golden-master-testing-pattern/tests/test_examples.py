import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / ".example-work"
TARGET = [sys.executable, str(ROOT / "examples" / "line_echo.py")]


def run(command):
    completed = subprocess.run(command, cwd=ROOT, text=True, capture_output=True, check=False)
    assert completed.returncode == 0, completed.stdout + completed.stderr
    return completed.stdout


def exercise_harness(harness_command, baseline_name):
    inputs = ROOT / "examples" / "inputs.txt"
    baseline = WORK / baseline_name
    run(harness_command + ["capture", str(inputs), str(baseline), "--"] + TARGET)
    output = run(harness_command + ["verify", str(inputs), str(baseline), "--"] + TARGET)
    assert "verified 3 cases" in output


def test_python_javascript_and_java_examples_capture_and_verify():
    shutil.rmtree(WORK, ignore_errors=True)
    WORK.mkdir()
    try:
        exercise_harness([sys.executable, str(ROOT / "examples" / "golden_master.py")], "python.tsv")
        exercise_harness(["node", str(ROOT / "examples" / "golden-master.js")], "javascript.tsv")

        classes = WORK / "classes"
        classes.mkdir()
        run(["javac", "-d", str(classes), str(ROOT / "examples" / "GoldenMaster.java")])
        exercise_harness(["java", "-cp", str(classes), "GoldenMaster"], "java.tsv")
    finally:
        shutil.rmtree(WORK, ignore_errors=True)
