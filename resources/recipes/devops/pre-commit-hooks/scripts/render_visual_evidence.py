import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from lab_common import SCRATCH, commit_all, git, prepare_node_repo, run


def main():
    if not shutil.which("vhs"):
        raise SystemExit("vhs is required to render terminal evidence")
    repo = SCRATCH / "visual-node"
    prepare_node_repo(repo)
    baseline = commit_all(repo, "chore: visual baseline")
    if baseline["exitCode"] != 0:
        raise RuntimeError("visual baseline commit failed:\n" + baseline["output"])
    git(repo, "config", "core.hooksPath", ".husky/_")
    result = run(["vhs", str(ROOT / "visual" / "partial-staging.tape")], ROOT, timeout=120)
    if result["exitCode"] != 0:
        raise RuntimeError("vhs render failed:\n" + result["output"])
    print("visual=pre-commit-hooks-partial-staging.gif")
    return 0


if __name__ == "__main__":
    sys.exit(main())
