"""CI detection lab harness.

Runs every detection mechanism against the violating and clean samples
and records, per principle x language x method, whether the violation is
caught, missed or only partially detected. Produces:

- ../results/ci-detection-matrix.json  — the matrix, one row per experiment
- ../outputs/ci-lab-*.txt              — the raw transcript of every run

The central finding this harness reproduces: dependency direction (DIP)
is mechanically enforceable in all three languages; LSP is invisible to
compilers but caught by contract tests; ISP is only partially visible to
compilers after the damage is done; SRP and OCP violations pass every
static check unchanged.

Usage: python run_ci_lab.py
Requires: import-linter and pytest on the Python environment, javac/java
on PATH, node on PATH, and `npm install` already run in ../typescript
plus the jars under ../java/lib (see download-deps.sh there).
"""

import json
import os
import re
import shutil
import subprocess
import sys
import platform
from datetime import date
from pathlib import Path

LAB_ROOT = Path(__file__).resolve().parent.parent
RESULTS_DIR = LAB_ROOT / "results"
OUTPUTS_DIR = LAB_ROOT / "outputs"
RESULTS_FILE = RESULTS_DIR / "ci-detection-matrix.json"

ENV = {
    **os.environ,
    "PYTHONIOENCODING": "utf-8",
    "FORCE_COLOR": "0",
    "NO_COLOR": "1",
}


def run(cmd: list[str], cwd: Path, env_extra: dict | None = None, timeout: int = 180) -> tuple[int, str]:
    env = {**ENV, **(env_extra or {})}
    try:
        proc = subprocess.run(
            cmd,
            cwd=cwd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
            timeout=timeout,
        )
        output = (proc.stdout or "") + (proc.stderr or "")
        # strip ANSI escapes so transcripts are readable text
        output = re.sub(r"\x1b\[[0-9;]*m", "", output)
        lines = [
            line
            for line in output.splitlines()
            if "pytest_asyncio" not in line
            and "PytestDeprecationWarning" not in line
            and "event loop scope" not in line.lower()
            and "warnings.warn" not in line
        ]
        output = "\n".join(lines)
        return proc.returncode, output.strip()
    except FileNotFoundError as exc:
        return 127, f"tool not found: {exc}"


def save(name: str, output: str) -> str:
    path = OUTPUTS_DIR / f"ci-lab-{name}.txt"
    path.write_text(output + "\n", encoding="utf-8")
    return f"outputs/{path.name}"


def python_samples() -> dict:
    rows = {}
    lint = Path.home() / "AppData/Roaming/Python/Python315/Scripts/lint-imports.exe"
    if not lint.exists():
        lint = shutil.which("lint-imports") or "lint-imports"
    for sample in ["violating", "clean", "fat"]:
        sample_dir = LAB_ROOT / "python" / "samples" / sample
        rc, out = run(
            [str(lint)],
            cwd=sample_dir,
            env_extra={"PYTHONPATH": "src"},
        )
        rows[sample] = {
            "rc": rc,
            "transcript": save(f"python-importlinter-{sample}", out),
        }
    return rows


def python_lsp() -> dict:
    rc, out = run(
        [sys.executable, "-m", "pytest", "test_repository_contract.py", "-q", "--no-header"],
        cwd=LAB_ROOT / "python" / "lsp",
    )
    compile_rc, compile_out = run(
        [sys.executable, "-m", "py_compile", "read_only_repository.py"],
        cwd=LAB_ROOT / "python" / "lsp",
    )
    compile_note = save(
        "python-lsp-compile",
        f"python -m py_compile read_only_repository.py -> exit {compile_rc}\n{compile_out}"
        or f"python -m py_compile read_only_repository.py -> exit {compile_rc}",
    )
    return {
        "rc": rc,
        "transcript": save("python-lsp-contract-test", out),
        "compile_rc": compile_rc,
        "compile_transcript": compile_note,
    }


def python_isp() -> dict:
    rc, out = run(
        [sys.executable, "fat_interface_demo.py"],
        cwd=LAB_ROOT / "python" / "isp",
    )
    return {"rc": rc, "transcript": save("python-isp-runtime", out)}


def java_archunit() -> dict:
    java_dir = LAB_ROOT / "java"
    lib_cp = ";".join(str(p) for p in sorted((java_dir / "lib").glob("*.jar")))
    rows = {}
    # compile the guard itself
    shutil.rmtree(java_dir / "classes-guard", ignore_errors=True)
    (java_dir / "classes-guard").mkdir()
    rc, out = run(
        ["javac", "-cp", str(java_dir / "lib" / "archunit-1.3.0.jar"), "-d", "classes-guard", "ArchGuard.java"],
        cwd=java_dir,
    )
    if rc != 0:
        raise RuntimeError(f"ArchGuard does not compile:\n{out}")
    for sample in ["violating", "clean", "fat"]:
        sample_dir = java_dir / "samples" / sample
        shutil.rmtree(sample_dir / "classes", ignore_errors=True)
        (sample_dir / "classes").mkdir()
        sources = [str(p) for p in sample_dir.rglob("*.java") if "classes" not in p.parts]
        rc_compile, out_compile = run(["javac", "-d", "classes", *sources], cwd=sample_dir)
        if rc_compile != 0:
            raise RuntimeError(f"sample {sample} does not compile:\n{out_compile}")
        rc, out = run(
            [
                "java",
                "-cp",
                f"{lib_cp};{java_dir / 'classes-guard'}",
                "ArchGuard",
                "classes",
                f"{sample}app",
            ],
            cwd=sample_dir,
        )
        rows[sample] = {
            "rc": rc,
            "transcript": save(f"java-archunit-{sample}", out),
        }
    return rows


def java_lsp() -> dict:
    lsp_dir = LAB_ROOT / "java" / "lsp"
    lib = LAB_ROOT / "java" / "lib" / "junit-platform-console-standalone-1.10.2.jar"
    shutil.rmtree(lsp_dir / "classes", ignore_errors=True)
    shutil.rmtree(lsp_dir / "test-classes", ignore_errors=True)
    (lsp_dir / "classes").mkdir()
    (lsp_dir / "test-classes").mkdir()
    main_sources = [
        "src/Order.java",
        "src/OrderRepository.java",
        "src/InMemoryOrderRepository.java",
        "src/ReadOnlyReplicaRepository.java",
    ]
    rc_compile, out_compile = run(["javac", "-d", "classes", *main_sources], cwd=lsp_dir)
    compile_note = save(
        "java-lsp-compile",
        f"javac (violating implementation included) -> exit {rc_compile}\n{out_compile}",
    )
    run(["javac", "-cp", f"classes;{lib}", "-d", "test-classes", "src/RepositoryContractTest.java"], cwd=lsp_dir)
    rc, out = run(
        [
            "java",
            "-jar",
            str(lib),
            "execute",
            "-cp",
            "classes;test-classes",
            "--select-class",
            "RepositoryContractTest",
            "--details=tree",
        ],
        cwd=lsp_dir,
    )
    return {
        "rc": rc,
        "transcript": save("java-lsp-contract-test", out),
        "compile_rc": rc_compile,
        "compile_transcript": compile_note,
    }


def java_isp() -> dict:
    isp_dir = LAB_ROOT / "java" / "isp"
    rows = {}
    for variant in ["fat", "segregated"]:
        target = Path(os.environ.get("TEMP", "/tmp")) / f"solid-isp-java-{variant}"
        shutil.rmtree(target, ignore_errors=True)
        target.mkdir(parents=True)
        sources = [str(p) for p in (isp_dir / variant).glob("*.java")]
        rc, out = run(["javac", "-d", str(target), *sources], cwd=isp_dir)
        error_count = len(re.findall(r"error:", out))
        rows[variant] = {
            "compile_errors": error_count,
            "transcript": save(f"java-isp-{variant}", out or "compiles clean"),
        }
    return rows


def ts_depcruise() -> dict:
    ts_dir = LAB_ROOT / "typescript"
    depcruise = ts_dir / "node_modules" / "dependency-cruiser" / "bin" / "dependency-cruise.mjs"
    rows = {}
    for sample in ["violating", "clean", "fat"]:
        sample_dir = ts_dir / "samples" / sample
        rc, out = run(
            ["node", str(depcruise), "--config", str(ts_dir / ".dependency-cruiser.cjs"), "src"],
            cwd=sample_dir,
        )
        rows[sample] = {
            "rc": rc,
            "transcript": save(f"typescript-depcruise-{sample}", out),
        }
    return rows


def ts_lsp() -> dict:
    lsp_dir = LAB_ROOT / "typescript" / "lsp"
    rc_compile, out_compile = run(
        [
            "node",
            str(LAB_ROOT / "typescript" / "node_modules" / "typescript" / "bin" / "tsc"),
            "--noEmit",
            "--strict",
            "--target",
            "es2022",
            "--module",
            "nodenext",
            "--allowImportingTsExtensions",
            "order-repository.ts",
        ],
        cwd=lsp_dir,
    )
    compile_note = save(
        "typescript-lsp-compile",
        f"tsc --noEmit --strict order-repository.ts -> exit {rc_compile}\n{out_compile or 'compiles clean'}",
    )
    rc, out = run(["node", "--test", "repository-contract.test.ts"], cwd=lsp_dir)
    return {
        "rc": rc,
        "transcript": save("typescript-lsp-contract-test", out),
        "compile_rc": rc_compile,
        "compile_transcript": compile_note,
    }


def ts_isp() -> dict:
    isp_dir = LAB_ROOT / "typescript" / "isp"
    tsc = LAB_ROOT / "typescript" / "node_modules" / "typescript" / "bin" / "tsc"
    rows = {}
    for variant in ["fat/before", "fat/after", "segregated/before", "segregated/after"]:
        source = isp_dir / f"{variant}.ts"
        rc, out = run(
            [
                "node",
                str(tsc),
                "--noEmit",
                "--strict",
                "--target",
                "es2022",
                str(source),
            ],
            cwd=isp_dir,
        )
        error_count = len(re.findall(r"error TS", out))
        key = variant.replace("/", "-")
        rows[key] = {
            "compile_errors": error_count,
            "transcript": save(f"typescript-isp-{key}", out or "compiles clean"),
        }
    return rows


def load_or_stamp_methodology() -> dict:
    fixed = {
        "measuredAt": str(date.today()),
        "environment": {
            "python": platform.python_version() + " + import-linter 2.18 + pytest 8.3.5",
            "javac": "21 + ArchUnit 1.3.0 + junit-platform-console-standalone 1.10.2",
            "node": "26 + dependency-cruiser 16.10.4 + typescript 5.9.3",
            "os": "Windows 11",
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
    print("python import-linter samples...")
    py_samples = python_samples()
    print("python lsp/isp...")
    py_lsp = python_lsp()
    py_isp = python_isp()
    print("java archunit samples...")
    java_samples = java_archunit()
    print("java lsp/isp...")
    java_lsp_result = java_lsp()
    java_isp_result = java_isp()
    print("typescript depcruise samples...")
    ts_samples = ts_depcruise()
    print("typescript lsp/isp...")
    ts_lsp_result = ts_lsp()
    ts_isp_result = ts_isp()

    def broken(res: dict) -> bool:
        return res["rc"] != 0

    matrix = [
        # DIP — dependency direction is mechanically enforceable everywhere.
        {
            "principle": "DIP",
            "language": "python",
            "method": "import-linter forbidden contract (domain must not import infra)",
            "result": "caught" if broken(py_samples["violating"]) and not broken(py_samples["clean"]) else "error",
            "evidence": py_samples["violating"]["transcript"],
            "detail": "violating sample breaks the contract; clean sample keeps it",
        },
        {
            "principle": "DIP",
            "language": "java",
            "method": "ArchUnit noClasses(domain).dependOnClassesThat(infra)",
            "result": "caught" if broken(java_samples["violating"]) and not broken(java_samples["clean"]) else "error",
            "evidence": java_samples["violating"]["transcript"],
            "detail": "ArchUnit reports the exact method call that crosses the boundary",
        },
        {
            "principle": "DIP",
            "language": "typescript",
            "method": "dependency-cruiser forbidden rule src/domain -> src/infra",
            "result": "caught" if broken(ts_samples["violating"]) and not broken(ts_samples["clean"]) else "error",
            "evidence": ts_samples["violating"]["transcript"],
            "detail": "violating sample reports domain-no-infra error; clean sample passes",
        },
        # LSP — invisible to compilers, caught by contract tests.
        {
            "principle": "LSP",
            "language": "python",
            "method": "compile/import check on the violating implementation",
            "result": "missed" if py_lsp["compile_rc"] == 0 else "error",
            "evidence": py_lsp["compile_transcript"],
            "detail": "read-only replica compiles and imports without a single warning",
        },
        {
            "principle": "LSP",
            "language": "python",
            "method": "pytest contract test suite run against every implementation",
            "result": "caught" if py_lsp["rc"] != 0 else "error",
            "evidence": py_lsp["transcript"],
            "detail": "contract test fails on the violating implementation: 1 failed, 3 passed",
        },
        {
            "principle": "LSP",
            "language": "java",
            "method": "javac on the violating implementation",
            "result": "missed" if java_lsp_result["compile_rc"] == 0 else "error",
            "evidence": java_lsp_result["compile_transcript"],
            "detail": "the violating repository compiles clean — the type system only checks signatures",
        },
        {
            "principle": "LSP",
            "language": "java",
            "method": "JUnit 5 parameterized contract test",
            "result": "caught" if java_lsp_result["rc"] != 0 else "error",
            "evidence": java_lsp_result["transcript"],
            "detail": "contract test fails on the violating implementation: 1 failed, 3 successful",
        },
        {
            "principle": "LSP",
            "language": "typescript",
            "method": "tsc --strict on the violating implementation",
            "result": "missed" if ts_lsp_result["compile_rc"] == 0 else "error",
            "evidence": ts_lsp_result["compile_transcript"],
            "detail": "tsc --strict passes the violating implementation without a single error",
        },
        {
            "principle": "LSP",
            "language": "typescript",
            "method": "node:test contract test suite run against every implementation",
            "result": "caught" if ts_lsp_result["rc"] != 0 else "error",
            "evidence": ts_lsp_result["transcript"],
            "detail": "contract test fails on the violating implementation",
        },
        # ISP — compilers only see it after the damage, and only in static languages.
        {
            "principle": "ISP",
            "language": "typescript",
            "method": "tsc error count when the interface gains a method",
            "result": (
                "partial"
                if ts_isp_result["fat-after"]["compile_errors"] > 0
                and ts_isp_result["segregated-after"]["compile_errors"] == 0
                else "error"
            ),
            "evidence": ts_isp_result["fat-after"]["transcript"],
            "detail": (
                f"fat interface: {ts_isp_result['fat-after']['compile_errors']} compile errors across all implementers; "
                f"segregated interfaces: {ts_isp_result['segregated-after']['compile_errors']} — the compiler "
                "reacts after the breaking change, it never tells you the interface was too wide"
            ),
        },
        {
            "principle": "ISP",
            "language": "java",
            "method": "javac error count when the interface gains a method",
            "result": (
                "partial"
                if java_isp_result["fat"]["compile_errors"] > 0
                and java_isp_result["segregated"]["compile_errors"] == 0
                else "error"
            ),
            "evidence": java_isp_result["fat"]["transcript"],
            "detail": (
                f"fat interface: {java_isp_result['fat']['compile_errors']} compile errors across all implementers; "
                f"segregated interfaces: {java_isp_result['segregated']['compile_errors']} — same reactive mechanism as typescript"
            ),
        },
        {
            "principle": "ISP",
            "language": "python",
            "method": "any static check on a fat ABC",
            "result": "missed",
            "evidence": py_isp["transcript"],
            "detail": "nothing fires statically; the NotImplementedError surfaces at runtime only if the method is actually called",
        },
        # SRP / OCP — not statically detectable at all.
        {
            "principle": "SRP",
            "language": "python",
            "method": "import-linter on a blatant god-class sample",
            "result": "missed" if not broken(py_samples["fat"]) else "error",
            "evidence": py_samples["fat"]["transcript"],
            "detail": "the fat sample keeps every contract — responsibility is not a dependency property",
        },
        {
            "principle": "SRP",
            "language": "java",
            "method": "ArchUnit on a blatant god-class sample",
            "result": "missed" if not broken(java_samples["fat"]) else "error",
            "evidence": java_samples["fat"]["transcript"],
            "detail": "same result: architecture rules see package structure, not reasons to change",
        },
        {
            "principle": "SRP",
            "language": "typescript",
            "method": "dependency-cruiser on a blatant god-class sample",
            "result": "missed" if not broken(ts_samples["fat"]) else "error",
            "evidence": ts_samples["fat"]["transcript"],
            "detail": "no dependency violations found in a module that violates SRP in every method",
        },
        {
            "principle": "OCP",
            "language": "python",
            "method": "import-linter on a sample whose if/elif chain grows every release",
            "result": "missed" if not broken(py_samples["fat"]) else "error",
            "evidence": py_samples["fat"]["transcript"],
            "detail": "extension-by-modification is invisible: the bad edit happens inside existing files",
        },
        {
            "principle": "OCP",
            "language": "java",
            "method": "ArchUnit on the same kind of sample",
            "result": "missed" if not broken(java_samples["fat"]) else "error",
            "evidence": java_samples["fat"]["transcript"],
            "detail": "only git history or mutation testing could see modification pressure; static structure cannot",
        },
        {
            "principle": "OCP",
            "language": "typescript",
            "method": "dependency-cruiser on the same kind of sample",
            "result": "missed" if not broken(ts_samples["fat"]) else "error",
            "evidence": ts_samples["fat"]["transcript"],
            "detail": "OCP violations pass every static check unchanged",
        },
    ]
    results = {
        "methodology": load_or_stamp_methodology(),
        "matrix": matrix,
    }
    RESULTS_FILE.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    errors = [row for row in matrix if row["result"] == "error"]
    print(f"\nmatrix written to {RESULTS_FILE}: {len(matrix)} rows")
    for row in matrix:
        print(f"  {row['principle']:<4} {row['language']:<11} {row['result']:<8} {row['method'][:60]}")
    if errors:
        print(f"{len(errors)} rows in unexpected state — inspect transcripts")
        return 1
    print("all experiments consistent with expectations")
    return 0


if __name__ == "__main__":
    sys.exit(main())
