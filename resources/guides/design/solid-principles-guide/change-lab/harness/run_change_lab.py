"""Change-cost lab harness.

Measures what applying a fixed change request costs in two architectures
of the same checkout service — a coupled variant and a SOLID-guided
variant — implemented in Python, Java and TypeScript.

For every language x variant x scenario cell the harness:

1. copies the baseline variant sources into a fresh workspace,
2. applies the scenario overlay (the files the change request touches),
3. diffs the resulting tree against the baseline, mechanically counting
   files added, files modified, lines added in new files and lines
   changed in existing files,
4. runs the scenario's verify script (compile + execute for Java,
   direct execution for Python and Node.js type-stripped TypeScript)
   and records pass/fail plus the captured output.

It also computes the negative-control metrics of each baseline: file
count, non-empty lines of code and abstraction count — the price the
SOLID variant charges before any change ever arrives.

Usage: python run_change_lab.py
Output: ../results/change-cost-matrix.json plus one transcript per cell
under ../outputs/.
"""

import difflib
import json
import os
import shutil
import subprocess
import sys
import platform
import tempfile
from datetime import date
from pathlib import Path

LAB_ROOT = Path(__file__).resolve().parent.parent
RESULTS_DIR = LAB_ROOT / "results"
OUTPUTS_DIR = LAB_ROOT / "outputs"
RESULTS_FILE = RESULTS_DIR / "change-cost-matrix.json"
DIFFS_DIR = RESULTS_DIR / "diffs"

LANGUAGES = ["python", "java", "typescript"]
VARIANTS = ["coupled", "solid"]
SCENARIOS = ["add-capped-discount", "preview-totals", "add-sms-channel"]

VERIFY_NAMES = {"_verify.py", "_verify.ts", "Verify.java"}
# Execution scaffolding the harness injects into workspaces; never part
# of the measured tree.
SCAFFOLD_NAMES = {"package.json"}


def non_empty_lines(text: str) -> int:
    return sum(1 for line in text.splitlines() if line.strip())


def count_abstractions(path: Path, language: str) -> int:
    count = 0
    for source in sorted(path.iterdir()):
        if not source.is_file():
            continue
        text = source.read_text(encoding="utf-8")
        if language == "python":
            count += text.count("@abstractmethod")
        elif language == "java":
            count += sum(
                1 for line in text.splitlines() if line.strip().startswith("public interface ")
            )
        elif language == "typescript":
            count += sum(
                1 for line in text.splitlines() if line.strip().startswith("export interface ")
            )
    return count


def baseline_metrics(language: str, variant: str) -> dict:
    path = LAB_ROOT / language / variant
    files = [f for f in sorted(path.iterdir()) if f.is_file()]
    loc = sum(non_empty_lines(f.read_text(encoding="utf-8")) for f in files)
    return {
        "files": len(files),
        "loc": loc,
        "abstractions": count_abstractions(path, language),
    }


def diff_metrics(baseline_dir: Path, workspace_dir: Path) -> dict:
    baseline = {
        f.name: f.read_text(encoding="utf-8")
        for f in baseline_dir.iterdir()
        if f.is_file()
    }
    workspace = {
        f.name: f.read_text(encoding="utf-8")
        for f in workspace_dir.iterdir()
        if f.is_file() and f.name not in VERIFY_NAMES and f.name not in SCAFFOLD_NAMES
    }
    files_added = sorted(set(workspace) - set(baseline))
    files_modified = sorted(
        name for name in set(workspace) & set(baseline) if workspace[name] != baseline[name]
    )
    lines_added_new = sum(non_empty_lines(workspace[name]) for name in files_added)
    lines_changed_existing = 0
    for name in files_modified:
        matcher = difflib.SequenceMatcher(
            None,
            baseline[name].splitlines(),
            workspace[name].splitlines(),
        )
        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag in {"replace", "delete", "insert"}:
                lines_changed_existing += max(i2 - i1, j2 - j1)
    return {
        "files_added": len(files_added),
        "files_modified": len(files_modified),
        "lines_added_in_new_files": lines_added_new,
        "lines_changed_in_existing_files": lines_changed_existing,
        "added_file_names": files_added,
        "modified_file_names": files_modified,
    }


def copy_sources(src_dir: Path, dest_dir: Path, skip_verify: bool) -> None:
    for source in sorted(src_dir.iterdir()):
        if not source.is_file():
            continue
        if skip_verify and source.name in VERIFY_NAMES:
            continue
        shutil.copy2(source, dest_dir / source.name)


def run_verify(language: str, workspace: Path) -> tuple[bool, str]:
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    try:
        if language == "python":
            proc = subprocess.run(
                [sys.executable, "_verify.py"],
                cwd=workspace,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                env=env,
                timeout=60,
            )
            output = (proc.stdout + proc.stderr).strip()
            return proc.returncode == 0, output
        if language == "java":
            classes = workspace / "classes"
            classes.mkdir(exist_ok=True)
            sources = [f.name for f in workspace.iterdir() if f.suffix == ".java"]
            compile_proc = subprocess.run(
                ["javac", "-d", "classes", *sources],
                cwd=workspace,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                env=env,
                timeout=120,
            )
            if compile_proc.returncode != 0:
                return False, "COMPILATION FAILED:\n" + compile_proc.stderr.strip()
            run_proc = subprocess.run(
                ["java", "-cp", "classes", "Verify"],
                cwd=workspace,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                env=env,
                timeout=60,
            )
            output = (run_proc.stdout + run_proc.stderr).strip()
            return run_proc.returncode == 0, output
        if language == "typescript":
            # Node type stripping needs a module-type hint local to the workspace.
            (workspace / "package.json").write_text('{"type": "module"}\n', encoding="utf-8")
            proc = subprocess.run(
                ["node", "_verify.ts"],
                cwd=workspace,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                env=env,
                timeout=60,
            )
            output = (proc.stdout + proc.stderr).strip()
            lines = [line for line in output.splitlines() if "Warning" not in line]
            return proc.returncode == 0, "\n".join(lines)
    except subprocess.TimeoutExpired:
        return False, "TIMEOUT"
    return False, f"unknown language: {language}"


def run_cell(language: str, variant: str, scenario: str) -> dict:
    baseline_dir = LAB_ROOT / language / variant
    scenario_dir = LAB_ROOT / language / "scenarios" / scenario / variant
    with tempfile.TemporaryDirectory() as tmp:
        workspace = Path(tmp)
        copy_sources(baseline_dir, workspace, skip_verify=True)
        copy_sources(scenario_dir, workspace, skip_verify=True)
        metrics = diff_metrics(baseline_dir, workspace)
        # Publish the unified diff of every modified existing file — the
        # evidence behind the line counts is the diff itself.
        DIFFS_DIR.mkdir(exist_ok=True)
        for name in metrics["modified_file_names"]:
            before = (baseline_dir / name).read_text(encoding="utf-8").splitlines()
            after = (workspace / name).read_text(encoding="utf-8").splitlines()
            diff_text = "\n".join(
                difflib.unified_diff(
                    before,
                    after,
                    fromfile=f"a/{name}",
                    tofile=f"b/{name}",
                    lineterm="",
                    n=3,
                )
            )
            diff_name = f"{language}-{variant}-{scenario}-{name}.diff"
            (DIFFS_DIR / diff_name).write_text(diff_text + "\n", encoding="utf-8")
        # Verify scripts arrive after measuring so they never count.
        copy_sources(scenario_dir, workspace, skip_verify=False)
        passed, output = run_verify(language, workspace)
    transcript = OUTPUTS_DIR / f"change-lab-{language}-{variant}-{scenario}.txt"
    transcript.write_text(output + "\n", encoding="utf-8")
    return {
        "language": language,
        "variant": variant,
        "scenario": scenario,
        **metrics,
        "verify_passed": passed,
        "verify_output_file": f"outputs/{transcript.name}",
    }


def load_or_stamp_methodology() -> dict:
    fixed = {
        "measuredAt": str(date.today()),
        "environment": {
            "python": platform.python_version(),
            "javac": "21",
            "node": "26 (native TypeScript type stripping)",
            "os": "Windows 11",
        },
        "metrics": {
            "lines": "non-empty lines; changed lines counted with difflib opcodes (replace/delete/insert)",
            "abstractions": "python: @abstractmethod count; java: public interface count; typescript: export interface count",
            "verify": "scenario verify scripts are copied in after measuring and never count toward the diff",
        },
    }
    if RESULTS_FILE.exists():
        try:
            existing = json.loads(RESULTS_FILE.read_text(encoding="utf-8"))
            stamped = existing.get("methodology", {}).get("measuredAt")
            if stamped:
                fixed["measuredAt"] = stamped
        except json.JSONDecodeError:
            pass
    return fixed


def main() -> int:
    RESULTS_DIR.mkdir(exist_ok=True)
    OUTPUTS_DIR.mkdir(exist_ok=True)
    cells = []
    failures = []
    for language in LANGUAGES:
        for variant in VARIANTS:
            for scenario in SCENARIOS:
                cell = run_cell(language, variant, scenario)
                cells.append(cell)
                status = "PASS" if cell["verify_passed"] else "FAIL"
                print(
                    f"{cell['language']:<10} {cell['variant']:<8} {cell['scenario']:<20} "
                    f"mod={cell['files_modified']} add={cell['files_added']} "
                    f"chglines={cell['lines_changed_in_existing_files']:<3} {status}"
                )
                if not cell["verify_passed"]:
                    failures.append(cell)
    baselines = {
        language: {variant: baseline_metrics(language, variant) for variant in VARIANTS}
        for language in LANGUAGES
    }
    results = {
        "methodology": load_or_stamp_methodology(),
        "baselines": baselines,
        "cells": cells,
    }
    RESULTS_FILE.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(f"\nresults written to {RESULTS_FILE}")
    if failures:
        print(f"{len(failures)} cells FAILED")
        return 1
    print("all cells passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
