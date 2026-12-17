"""Regeneration drill: the central experiment of the partial class pattern.

Copies the C# project to a scratch directory and runs two scenarios against
the deterministic scaffold (scaffold_customer.py):

1. custom-file scenario: hand-written logic lives in Customer.custom.cs.
   The scaffold runs again. The file must survive byte for byte.
2. control scenario: the same hand-written logic is added INSIDE
   Customer.generated.cs. The scaffold runs again. The method must be gone.

Every expectation is asserted: if the scaffold stopped overwriting, or the
custom file were clobbered, the drill exits non-zero.
"""

import hashlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from scaffold_customer import scaffold  # noqa: E402

LOYALTY_METHOD = """
    // hand-written customization added inside the generated file (a mistake)
    public string LoyaltyTier()
    {
        return "gold";
    }
"""


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(cmd: list[str], cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=cwd, text=True, capture_output=True)


def dotnet(args: list[str], cwd: Path) -> subprocess.CompletedProcess:
    import os

    root = os.environ.get("DOTNET_ROOT")
    exe = str(Path(root) / "dotnet.exe") if root and (Path(root) / "dotnet.exe").exists() else "dotnet"
    return run([exe, *args], cwd)


def inject_loyalty_method(generated: Path) -> None:
    stripped = generated.read_text(encoding="utf-8").rstrip()
    if not stripped.endswith("}"):
        raise ValueError("unexpected generated file shape")
    body = stripped[:-1].rstrip() + "\n" + LOYALTY_METHOD.strip("\n") + "}\n"
    generated.write_text(body, encoding="utf-8", newline="\n")


def main() -> int:
    lines = []
    failures = []

    with tempfile.TemporaryDirectory() as tmp:
        workdir = Path(tmp) / "project"
        shutil.copytree(ROOT / "csharp", workdir, ignore=shutil.ignore_patterns("bin", "obj"))

        generated = workdir / "Customer.generated.cs"
        custom = workdir / "Customer.custom.cs"

        scaffold(workdir)
        baseline_generated_hash = sha256(generated)
        custom_before = sha256(custom)
        lines.append(f"baseline scaffold: Customer.generated.cs {baseline_generated_hash[:12]}… ({generated.stat().st_size} bytes)")

        lines.append("")
        lines.append("scenario A — hand-written logic in Customer.custom.cs")
        scaffold(workdir)
        custom_after = sha256(custom)
        regenerated_hash = sha256(generated)
        lines.append(f"  regenerate: Customer.generated.cs restored to scaffold baseline: {regenerated_hash == baseline_generated_hash}")
        lines.append(f"  Customer.custom.cs sha256 before regen:  {custom_before[:16]}…")
        lines.append(f"  Customer.custom.cs sha256 after regen:   {custom_after[:16]}…")
        lines.append(f"  custom file survived byte for byte: {custom_before == custom_after}")
        if not (custom_before == custom_after and regenerated_hash == baseline_generated_hash):
            failures.append("scenario A: custom file did not survive or scaffold failed to restore baseline")

        build = dotnet(["build", "--nologo", "-v", "q"], workdir)
        lines.append(f"  dotnet build after regeneration: {'success' if build.returncode == 0 else 'FAILED'}")
        if build.returncode != 0:
            failures.append(f"scenario A: build failed after regeneration\n{build.stdout}\n{build.stderr}")

        lines.append("")
        lines.append("scenario B — the same logic added INSIDE Customer.generated.cs (control)")
        inject_loyalty_method(generated)
        edited_text = generated.read_text(encoding="utf-8")
        lines.append(f"  LoyaltyTier present after hand edit: {'LoyaltyTier' in edited_text}")

        build = dotnet(["build", "--nologo", "-v", "q"], workdir)
        lines.append(f"  dotnet build with hand edit inside generated file: {'success' if build.returncode == 0 else 'FAILED'}")
        if build.returncode != 0:
            failures.append(f"scenario B: build with injected method failed unexpectedly\n{build.stdout}\n{build.stderr}")

        scaffold(workdir)
        regen_text = generated.read_text(encoding="utf-8")
        restored = sha256(generated) == baseline_generated_hash
        lines.append(f"  regenerate: LoyaltyTier still present: {'LoyaltyTier' in regen_text}")
        lines.append(f"  regenerate: file hash restored to scaffold baseline: {restored}")
        lines.append("  hand-written lines inside the generated file: lost")
        if "LoyaltyTier" in regen_text or not restored:
            failures.append("scenario B: scaffold failed to destroy the injected method")

        lines.append("")
        lines.append("verdict: what survives regeneration is decided by WHERE the code lives,")
        lines.append("not by what it does — the merge into one type is what lets the split exist.")

    out = "\n".join(lines) + "\n"
    print(out)
    if failures:
        for failure in failures:
            print(f"FAIL: {failure}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
