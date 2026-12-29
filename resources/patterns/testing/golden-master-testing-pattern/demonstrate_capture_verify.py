"""Generate and validate static capture/verify transcript evidence."""

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WORK = ROOT / ".capture-verify-work"
OUTPUTS = ROOT / "outputs"
TRANSCRIPT = OUTPUTS / "capture-verify-transcript.txt"


def run(command, cwd=ROOT):
    return subprocess.run(command, cwd=cwd, text=True, capture_output=True, check=False, timeout=30)


def prepare_workdir():
    shutil.rmtree(WORK, ignore_errors=True)
    WORK.mkdir()
    shutil.copy2(ROOT / "examples" / "golden_master.py", WORK / "golden_master.py")
    shutil.copy2(ROOT / "examples" / "inputs.txt", WORK / "inputs.txt")
    shutil.copy2(ROOT / "examples" / "line_echo.py", WORK / "original.py")
    source = (ROOT / "examples" / "line_echo.py").read_text(encoding="utf-8")
    old = "print(line.strip().upper()[::-1])"
    if old not in source:
        raise RuntimeError("capture/verify mutation target not found in examples/line_echo.py")
    (WORK / "mutant.py").write_text(source.replace(old, "print(line.strip().upper())", 1), encoding="utf-8", newline="\n")


def scenario_commands():
    return [
        ["python", "golden_master.py", "capture", "inputs.txt", "baseline.tsv", "--", "python", "original.py"],
        ["python", "golden_master.py", "verify", "inputs.txt", "baseline.tsv", "--", "python", "original.py"],
        ["python", "golden_master.py", "verify", "inputs.txt", "baseline.tsv", "--", "python", "mutant.py"],
    ]


def run_scenario():
    return [run(command, cwd=WORK) for command in scenario_commands()]


def validate_results(results):
    capture, passing, failing = results
    if capture.returncode != 0 or "captured 3 cases" not in capture.stdout:
        raise RuntimeError("capture command did not capture 3 cases:\n" + capture.stdout + capture.stderr)
    if passing.returncode != 0 or "verified 3 cases" not in passing.stdout:
        raise RuntimeError("verify command did not pass the unchanged target:\n" + passing.stdout + passing.stderr)
    if failing.returncode != 1 or failing.stderr.count("expected ") != 3:
        raise RuntimeError("mutated target did not produce three hash mismatches:\n" + failing.stdout + failing.stderr)


def validate_scenario():
    validate_results(run_scenario())


def transcript_text(results):
    lines = []
    for command, completed in zip(scenario_commands(), results):
        lines.append("golden-master$ " + " ".join(command))
        output = (completed.stdout + completed.stderr).strip()
        if output:
            lines.extend(output.splitlines())
    lines.append("golden-master$ echo verify_exit=$?")
    lines.append(f"verify_exit={results[-1].returncode}")
    return "\n".join(lines) + "\n"


def main():
    OUTPUTS.mkdir(exist_ok=True)
    prepare_workdir()
    try:
        results = run_scenario()
        validate_results(results)
        TRANSCRIPT.write_text(transcript_text(results), encoding="utf-8", newline="\n")
    finally:
        shutil.rmtree(WORK, ignore_errors=True)
    print(f"wrote {TRANSCRIPT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
