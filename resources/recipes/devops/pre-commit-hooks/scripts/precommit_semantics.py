import subprocess
import sys

from lab_common import SCRATCH, git, init_git_repo, remove_tree, run, transcript_sections, write_lf


def precommit_binary():
    venv = SCRATCH / "example-venv"
    if sys.platform.startswith("win"):
        binary = venv / "Scripts" / "pre-commit.exe"
        python = venv / "Scripts" / "python.exe"
    else:
        binary = venv / "bin" / "pre-commit"
        python = venv / "bin" / "python"
    if binary.exists():
        return binary
    subprocess.run([sys.executable, "-m", "venv", str(venv)], check=True)
    subprocess.run([str(python), "-m", "pip", "install", "-q", "pre-commit==4.7.0"], check=True)
    return binary


def fresh_repo(target):
    if target.exists():
        remove_tree(target)
    (target / "scripts").mkdir(parents=True)
    init_git_repo(target)


def commit_fixture(target):
    git(target, "add", ".")
    baseline = git(target, "commit", "-m", "chore: semantics baseline")
    if baseline["exitCode"] != 0:
        raise RuntimeError("pre-commit semantics baseline failed:\n" + baseline["output"])


def run_autofix_case():
    target = SCRATCH / "precommit-autofix-semantics"
    fresh_repo(target)
    write_lf(
        target / ".pre-commit-local.yaml",
        "repos:\n  - repo: local\n    hooks:\n      - id: ensure-newline\n        name: ensure newline\n        entry: python scripts/ensure_newline.py\n        language: system\n        types: [python]\n",
    )
    write_lf(
        target / "scripts" / "ensure_newline.py",
        r'''import sys
from pathlib import Path

for name in sys.argv[1:]:
    path = Path(name)
    data = path.read_bytes()
    if data and not data.endswith(b"\n"):
        path.write_bytes(data + b"\n")
''',
    )
    commit_fixture(target)
    binary = precommit_binary()
    install = run([str(binary), "install", "-c", ".pre-commit-local.yaml"], target, timeout=60)
    if install["exitCode"] != 0:
        raise RuntimeError("pre-commit install failed:\n" + install["output"])

    (target / "bad.py").write_bytes(b"print('missing newline')")
    git(target, "add", "bad.py")
    first_commit = git(target, "commit", "-m", "test: framework autofix")
    cached_diff = git(target, "diff", "--cached", "--", "bad.py")
    work_diff = git(target, "diff", "--", "bad.py")
    working_tree_fixed = (target / "bad.py").read_bytes().endswith(b"\n")
    git(target, "add", "bad.py")
    second_commit = git(target, "commit", "-m", "test: framework autofix")
    final_show = git(target, "show", "HEAD:bad.py")
    transcript = transcript_sections(
        "precommit-autofix-requires-restaging",
        [first_commit, cached_diff, work_diff, second_commit, final_show],
    )
    checks = {
        "first commit rejected": first_commit["exitCode"] != 0,
        "framework reports files modified": "files were modified by this hook" in first_commit["output"],
        "cached snapshot kept missing newline": "\\ No newline at end of file" in cached_diff["stdout"],
        "working tree received fix": working_tree_fixed and "\\ No newline at end of file" in work_diff["stdout"],
        "restaged commit accepted": second_commit["exitCode"] == 0,
        "final commit contains newline": final_show["stdout"].endswith("\n"),
    }
    return {
        "name": "precommit-autofix-requires-restaging",
        "transcript": transcript,
        "checks": checks,
        "status": "passed" if all(checks.values()) else "failed",
    }


def run_untracked_case():
    target = SCRATCH / "precommit-untracked-semantics"
    fresh_repo(target)
    write_lf(
        target / ".pre-commit-local.yaml",
        "repos:\n  - repo: local\n    hooks:\n      - id: list-python-files\n        name: list python files\n        entry: python scripts/list_files.py\n        language: system\n        types: [python]\n",
    )
    write_lf(
        target / "scripts" / "list_files.py",
        'import sys\n\nprint("FILES=" + ",".join(sys.argv[1:]))\nraise SystemExit(1)\n',
    )
    commit_fixture(target)
    binary = precommit_binary()
    write_lf(target / "tracked.py", 'print("tracked")\n')
    git(target, "add", "tracked.py")
    write_lf(target / "untracked.py", 'print("untracked")\n')
    result = run(
        [str(binary), "run", "--all-files", "-c", ".pre-commit-local.yaml", "--verbose"],
        target,
        timeout=120,
    )
    transcript = transcript_sections("precommit-all-files-skips-untracked", [result])
    checks = {
        "hook exposes file list": "FILES=" in result["output"],
        "tracked file included": "tracked.py" in result["output"],
        "untracked file excluded": "untracked.py" not in result["output"],
        "intentional hook failure visible": result["exitCode"] != 0,
    }
    return {
        "name": "precommit-all-files-skips-untracked",
        "transcript": transcript,
        "checks": checks,
        "status": "passed" if all(checks.values()) else "failed",
    }


def run_precommit_semantics():
    return [run_autofix_case(), run_untracked_case()]
