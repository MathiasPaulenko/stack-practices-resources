"""Regenerates every evidence artifact of the partial-class-pattern companion.

Each step asserts what it claims: if the compiler stopped merging partials,
if regeneration stopped overwriting, or if Java/Python/JavaScript suddenly
grew real partial classes, the harness exits non-zero instead of producing
stale evidence.
"""

import csv
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUTS = ROOT / "outputs"
EVIDENCE = ROOT / "evidence"

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scaffold_customer import scaffold  # noqa: E402

CHECKS = []


def check(name: str, ok: bool, detail: str = "") -> None:
    CHECKS.append((name, ok))
    print(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}")


def run(cmd: list[str], cwd: Path | None = None, env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=cwd, text=True, capture_output=True, env=env)


def dotnet_exe() -> str:
    root = os.environ.get("DOTNET_ROOT")
    if root and (Path(root) / "dotnet.exe").exists():
        return str(Path(root) / "dotnet.exe")
    if root and (Path(root) / "dotnet").exists():
        return str(Path(root) / "dotnet")
    return "dotnet"


def dotnet(args: list[str], cwd: Path) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    env.setdefault("DOTNET_CLI_TELEMETRY_OPTOUT", "1")
    env.setdefault("DOTNET_NOLOGO", "1")
    return run([dotnet_exe(), *args], cwd, env=env)


def write_output(name: str, content: str) -> None:
    OUTPUTS.mkdir(exist_ok=True)
    (OUTPUTS / name).write_text(content, encoding="utf-8", newline="\n")


def main() -> int:
    csharp = ROOT / "csharp"

    # 0. restore deterministic scaffold state
    scaffold(csharp)

    # 1. dotnet demo run
    for stale in (csharp / "bin", csharp / "obj"):
        if stale.exists():
            shutil.rmtree(stale)
    demo = dotnet(["run"], csharp)
    check("csharp demo runs", demo.returncode == 0)
    write_output("dotnet-run.txt", demo.stdout)

    # 2. reflection probe
    probe = dotnet(["run", "--", "probe"], csharp)
    check("reflection probe runs", probe.returncode == 0)
    merged = "same declaring type: True" in probe.stdout
    single = "types named 'Customer' in assembly: 1" in probe.stdout
    check("compiler merges partials into one type", merged and single)
    check("GeneratedRegex partial method implemented", "EmailFormat partial method implemented: True" in probe.stdout)
    write_output("merged-type-reflection.txt", probe.stdout)

    # 3. source generator evidence
    gen_dir = csharp / "obj" / "GeneratedFiles"
    emitted = sorted(gen_dir.rglob("*.g.cs")) if gen_dir.exists() else []
    check("source generator emitted a .g.cs file", len(emitted) >= 1)
    sg_lines = []
    if emitted:
        target = emitted[0]
        text = target.read_text(encoding="utf-8-sig")
        total = len(text.splitlines())
        declares_partial = "partial class Customer" in text
        implements_method = "partial global::System.Text.RegularExpressions.Regex EmailFormat()" in text
        check("emitted file completes partial class Customer", declares_partial and implements_method)
        excerpt = []
        for line in text.splitlines():
            if "partial class Customer" in line or "EmailFormat() =>" in line:
                excerpt.append(line.rstrip())
        sg_lines.append("generator: System.Text.RegularExpressions.Generator (ships with the .NET SDK)")
        sg_lines.append(f"emitted file: {target.name} — {total} lines, written under obj/GeneratedFiles during compilation")
        sg_lines.append("the generator wrote a third fragment of partial class Customer that the developer never edits:")
        sg_lines.append("")
        sg_lines.extend("    " + line for line in excerpt)
        sg_lines.append("")
        sg_lines.append("the hand-written file only declares the signature; the implementation above is produced at build time")
    write_output("source-generator-files.txt", "\n".join(sg_lines) + "\n")

    # 4. regeneration drill
    drill = run([sys.executable, str(ROOT / "scripts" / "regeneration_drill.py")], ROOT)
    check("regeneration drill passes", drill.returncode == 0)
    check(
        "drill proves custom survives and control is lost",
        "custom file survived byte for byte: True" in drill.stdout and "LoyaltyTier still present: False" in drill.stdout,
    )
    write_output("regeneration-drill.txt", drill.stdout)

    # 5. java boundary
    java_dir = ROOT / "java"
    java_lines = []
    with tempfile.TemporaryDirectory() as tmp:
        compile_main = run(["javac", "-d", tmp, "CustomerBase.java", "Customer.java", "BoundaryProbe.java"], java_dir)
        check("java positive probe compiles", compile_main.returncode == 0)
        probe_run = run(["java", "-cp", tmp, "BoundaryProbe"], java_dir) if compile_main.returncode == 0 else compile_main
        check("java probe runs", probe_run.returncode == 0)
        java_lines.append("== positive probe: inheritance approach ==")
        java_lines.append(probe_run.stdout.strip())
        java_lines.append("")
        java_lines.append("== negative control: the scaffolded base calls a hand-written method ==")
        compile_bad = run(["javac", "-d", tmp, "CustomerBase.java", "InvalidProbe.java"], java_dir)
        check("java InvalidProbe MUST fail compilation", compile_bad.returncode != 0)
        check("java error is cannot find symbol", "cannot find symbol" in compile_bad.stderr)
        java_lines.append(compile_bad.stderr.strip())
    write_output("java-boundary.txt", "\n".join(java_lines) + "\n")

    # 6. python boundary
    py = run([sys.executable, "boundary_probe.py"], ROOT / "python")
    check("python probe runs", py.returncode == 0)
    check(
        "python patch is runtime-only (AttributeError before import)",
        "before patch import — describe() raises AttributeError" in py.stdout,
    )
    write_output("python-boundary.txt", py.stdout)

    # 7. node boundary
    js = run(["node", "boundary-probe.js"], ROOT / "node")
    check("node probe runs", js.returncode == 0)
    check(
        "js prototype extension is runtime-only (TypeError before require)",
        "before patch require — describe() throws TypeError" in js.stdout,
    )
    write_output("js-boundary.txt", js.stdout)

    # 8. evidence matrix — every row cites the probe that verifies it
    EVIDENCE.mkdir(exist_ok=True)
    rows = [
        {
            "language": "csharp",
            "mechanism": "native partial class",
            "single_type": "yes",
            "compile_time_checked": "yes",
            "generated_can_call_custom": "yes — partial methods; unimplemented calls are removed",
            "custom_survives_regeneration": "yes",
            "verified_by": "outputs/merged-type-reflection.txt + outputs/regeneration-drill.txt",
        },
        {
            "language": "java",
            "mechanism": "inheritance from scaffolded base (generation gap)",
            "single_type": "no — two types in a hierarchy",
            "compile_time_checked": "yes",
            "generated_can_call_custom": "no — compile error unless the scaffold declares abstract hooks",
            "custom_survives_regeneration": "yes — the subclass file is separate",
            "verified_by": "outputs/java-boundary.txt",
        },
        {
            "language": "python",
            "mechanism": "monkey-patch the scaffolded class",
            "single_type": "yes — the same object is mutated",
            "compile_time_checked": "no",
            "generated_can_call_custom": "yes but unguarded — AttributeError if the patch never runs",
            "custom_survives_regeneration": "yes — the patch module is separate",
            "verified_by": "outputs/python-boundary.txt",
        },
        {
            "language": "javascript",
            "mechanism": "prototype extension of the scaffolded class",
            "single_type": "yes — the same prototype is mutated",
            "compile_time_checked": "no",
            "generated_can_call_custom": "yes but unguarded — TypeError if the patch never runs",
            "custom_survives_regeneration": "yes — the patch module is separate",
            "verified_by": "outputs/js-boundary.txt",
        },
    ]
    csv_path = EVIDENCE / "language-boundary.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f"wrote {csv_path}")

    failed = [c for c in CHECKS if not c[1]]
    print(f"\n{len(CHECKS) - len(failed)} passed, {len(failed)} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
