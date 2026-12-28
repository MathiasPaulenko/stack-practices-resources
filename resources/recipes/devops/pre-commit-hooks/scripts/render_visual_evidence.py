import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from lab_common import SCRATCH, commit_all, git, prepare_node_repo, run, write_lf


def optimize_gif(path):
    optimized = path.with_suffix(".optimized.gif")
    if optimized.exists():
        optimized.unlink()
    npx = "npx.cmd" if sys.platform.startswith("win") else "npx"
    result = run([npx, "-y", "gifsicle", "-O3", "-o", str(optimized), str(path)], ROOT, timeout=120)
    if result["exitCode"] == 0 and optimized.exists():
        optimized.replace(path)


def render_tape(repo, tape):
    template = (ROOT / "visual" / tape).read_text(encoding="utf-8")
    rendered = template.replace("__VISUAL_REPO_POSIX__", repo.resolve().as_posix())
    rendered_path = SCRATCH / f"rendered-{tape}"
    write_lf(rendered_path, rendered)
    result = run(["vhs", str(rendered_path)], ROOT, timeout=180)
    if result["exitCode"] != 0:
        raise RuntimeError(f"vhs render failed for {tape}:\n" + result["output"])


def main():
    if not shutil.which("vhs"):
        raise SystemExit("vhs is required to render terminal evidence")
    repo = SCRATCH / "visual-node"
    prepare_node_repo(repo)
    commit_msg = repo / ".husky" / "commit-msg"
    if commit_msg.exists():
        commit_msg.unlink()
    baseline = commit_all(repo, "chore: visual baseline")
    if baseline["exitCode"] != 0:
        raise RuntimeError("visual baseline commit failed:\n" + baseline["output"])
    git(repo, "config", "core.hooksPath", ".husky/_")
    tapes = [
        "partial-staging.tape",
        "lint-fail-fix-pass.tape",
    ]
    outputs = {
        "partial-staging.tape": ROOT / "visual" / "pre-commit-hooks-partial-staging.gif",
        "lint-fail-fix-pass.tape": ROOT / "visual" / "pre-commit-hooks-lint-fail-fix-pass.gif",
    }
    outer_head_before = git(ROOT, "rev-parse", "HEAD")["stdout"].strip()
    for tape in tapes:
        render_tape(repo, tape)
        optimize_gif(outputs[tape])
    outer_head_after = git(ROOT, "rev-parse", "HEAD")["stdout"].strip()
    if outer_head_after != outer_head_before:
        raise RuntimeError("VHS changed the outer repository HEAD; the tape escaped its disposable repo")
    print("visual=" + ",".join(tapes))
    return 0


if __name__ == "__main__":
    sys.exit(main())
