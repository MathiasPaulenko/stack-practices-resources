import json
import os
import platform
import re
import shutil
import subprocess
import sys

from lab_common import (
    ROOT,
    SCRATCH,
    RESULTS,
    docker_path,
    download_gitleaks,
    ensure_dirs,
    git,
    init_git_repo,
    measured_at,
    remove_tree,
    run,
    transcript_sections,
    write_lf,
)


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


def copy_tree(src, dst):
    if dst.exists():
        remove_tree(dst)
    shutil.copytree(src, dst)


def validate_python():
    target = SCRATCH / "python-precommit-check"
    if target.exists():
        remove_tree(target)
    target.mkdir(parents=True)
    shutil.copy2(ROOT / ".pre-commit-config.yaml", target / ".pre-commit-config.yaml")
    shutil.copytree(ROOT / "examples" / "python-precommit" / "src", target / "src")
    init_git_repo(target)
    git(target, "add", ".")
    binary = precommit_binary()
    gitleaks = download_gitleaks(SCRATCH / "tools" / "gitleaks")
    env = {"PATH": str(gitleaks.parent) + os.pathsep + os.environ.get("PATH", "")}
    result = run([str(binary), "run", "--all-files"], target, timeout=600, env=env)
    transcript = transcript_sections("python-precommit-run", [result])
    plain = re.sub(chr(27) + r"\[[0-9;]*m", "", result["output"]).replace(" ", "")
    return {
        "name": "python-precommit-run",
        "transcript": transcript,
        "checks": {
            "run succeeds": result["exitCode"] == 0,
            "black passed": re.search(r"black\.+Passed", plain) is not None,
            "flake8 passed": re.search(r"flake8\.+Passed", plain) is not None,
            "mypy passed": re.search(r"mypy\.+Passed", plain) is not None,
        },
    }


def java_command(target):
    return [
        "docker", "run", "--rm",
        "-v", f"{docker_path(target)}:/work",
        "-w", "/work",
        "maven:3.9.11-eclipse-temurin-21",
        "sh", "-lc", "mvn -q spotless:check",
    ]


def validate_java():
    passing = SCRATCH / "java-spotless-pass"
    copy_tree(ROOT / "examples" / "java-maven", passing)
    pass_result = run(java_command(passing), ROOT, timeout=600)
    pass_transcript = transcript_sections("java-spotless-check-pass", [pass_result])

    failing = SCRATCH / "java-spotless-fail"
    copy_tree(ROOT / "examples" / "java-maven", failing)
    write_lf(
        failing / "src/main/java/com/stackpractices/App.java",
        'package com.stackpractices;\n\npublic class App {\n  public static void main(String[] args) {System.out.println("bad format");}\n}\n',
    )
    fail_result = run(java_command(failing), ROOT, timeout=600)
    fail_transcript = transcript_sections("java-spotless-check-fail", [fail_result])
    return [
        {
            "name": "java-spotless-check-pass",
            "transcript": pass_transcript,
            "checks": {"formatted example passes": pass_result["exitCode"] == 0},
        },
        {
            "name": "java-spotless-check-fail",
            "transcript": fail_transcript,
            "checks": {
                "bad formatting fails": fail_result["exitCode"] != 0,
                "spotless reports violation": "format violations" in fail_result["output"] or "spotless" in fail_result["output"].lower(),
            },
        },
    ]


def main():
    ensure_dirs()
    validations = [validate_python(), *validate_java()]
    payload = {
        "methodology": {
            "measuredAt": measured_at(),
            "os": platform.platform(),
            "scope": "Copy-paste artifacts validated in clean scratch copies. Java runs in the pinned Maven/Temurin container already used by the lab; Python pre-commit uses a pinned pre-commit installation and the pinned gitleaks binary.",
        },
        "validations": validations,
    }
    (RESULTS / "example-validation.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    failed = []
    for item in validations:
        if not all(item["checks"].values()):
            failed.append(item["name"])
    print(f"validations={len(validations)} failed={len(failed)}")
    if failed:
        print("failed=" + ",".join(failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
