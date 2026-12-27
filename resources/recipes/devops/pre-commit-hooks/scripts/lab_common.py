import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
import zipfile
import tarfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRATCH = ROOT / "scratch"
RESULTS = ROOT / "results"
TRANSCRIPTS = RESULTS / "transcripts"
NODE_FILES = [
    "package.json",
    "package-lock.json",
    "eslint.config.js",
    ".prettierrc.json",
    ".lintstagedrc.js",
    "commitlint.config.js",
    ".gitattributes",
]


def ensure_dirs():
    SCRATCH.mkdir(exist_ok=True)
    RESULTS.mkdir(exist_ok=True)
    TRANSCRIPTS.mkdir(parents=True, exist_ok=True)


def remove_tree(path):
    def retry(func, target, exc_info):
        try:
            os.chmod(target, 0o777)
        except OSError:
            pass
        func(target)

    if path.exists():
        shutil.rmtree(path, onexc=retry)


def write_lf(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def command_text(command):
    if isinstance(command, str):
        return command
    return " ".join(str(part) for part in command)


def run(command, cwd, timeout=120, env=None):
    merged_env = os.environ.copy()
    if env:
        merged_env.update(env)
    proc = subprocess.run(
        command,
        cwd=cwd,
        shell=isinstance(command, str),
        text=True,
        encoding="utf-8",
        errors="replace",
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=timeout,
        env=merged_env,
    )
    return {
        "command": command_text(command),
        "exitCode": proc.returncode,
        "stdout": proc.stdout,
        "stderr": "",
        "output": proc.stdout,
    }


def transcript_sections(name, sections):
    ensure_dirs()
    chunks = []
    for section in sections:
        if "text" in section:
            chunks.append(section["text"].rstrip() + "\n")
            continue
        chunks.append(f"$ {section['command']}\n")
        chunks.append(section["output"].rstrip() + "\n")
        chunks.append(f"[exit {section['exitCode']}]\n")
    path = TRANSCRIPTS / f"{name}.txt"
    path.write_bytes("\n".join(chunks).encode("utf-8"))
    return path.name


def git(repo, *args, check=False):
    result = run(["git", *args], repo)
    if check and result["exitCode"] != 0:
        raise RuntimeError(f"git {' '.join(args)} failed:\n{result['output']}")
    return result


def reset_repo(repo):
    git(repo, "reset", "--hard", "HEAD")
    git(repo, "clean", "-fd")


def copy_node_template(target):
    if target.exists():
        remove_tree(target)
    target.mkdir(parents=True)
    for name in NODE_FILES:
        shutil.copy2(ROOT / name, target / name)
    shutil.copytree(ROOT / ".husky", target / ".husky")
    write_lf(target / ".gitignore", "node_modules/\n")


def init_git_repo(repo):
    git(repo, "init", "-q", check=True)
    git(repo, "config", "user.email", "lab@example.com")
    git(repo, "config", "user.name", "Hook Lab")


def prepare_node_repo(repo):
    copy_node_template(repo)
    init_git_repo(repo)
    install = run("npm ci --no-audit --no-fund", repo, timeout=180)
    if install["exitCode"] != 0:
        raise RuntimeError("npm ci failed:\n" + install["output"])
    return install


def commit_all(repo, message):
    git(repo, "add", ".")
    return git(repo, "commit", "-m", message)


def baseline_node_repo(repo):
    install = prepare_node_repo(repo)
    baseline = commit_all(repo, "chore: baseline")
    if baseline["exitCode"] != 0:
        raise RuntimeError("baseline commit failed:\n" + baseline["output"])
    return install, baseline


def measured_at():
    path = RESULTS / "edge-cases.json"
    if path.exists():
        try:
            prior = json.loads(path.read_text(encoding="utf-8")).get("methodology", {})
        except json.JSONDecodeError:
            prior = {}
        if prior.get("measuredAt"):
            return prior["measuredAt"]
    return date.today().isoformat()


def package_version(package):
    lock = json.loads((ROOT / "package-lock.json").read_text(encoding="utf-8"))
    return lock.get("packages", {}).get(f"node_modules/{package}", {}).get("version", "unknown")


def node_versions():
    node = run(["node", "--version"], ROOT)["stdout"].strip().lstrip("v")
    npm = run("npm --version", ROOT)["stdout"].strip()
    git_version = run(["git", "--version"], ROOT)["stdout"].strip().replace("git version ", "")
    return {
        "node": node,
        "npm": npm,
        "git": git_version,
        "python": sys.version.split()[0],
        "eslint": package_version("eslint"),
        "prettier": package_version("prettier"),
        "husky": package_version("husky"),
        "lint-staged": package_version("lint-staged"),
        "typescript": package_version("typescript"),
        "commitlintCli": package_version("@commitlint/cli"),
    }


def docker_available():
    return run(["docker", "--version"], ROOT, timeout=15)["exitCode"] == 0


def docker_path(path):
    raw = str(path.resolve()).replace("\\", "/")
    return raw


def download_gitleaks(tools_dir):
    ensure_dirs()
    system = sys.platform
    tools_dir.mkdir(parents=True, exist_ok=True)
    if system.startswith("win"):
        binary = tools_dir / "gitleaks.exe"
        if binary.exists():
            return binary
        archive = tools_dir / "gitleaks.zip"
        url = "https://github.com/gitleaks/gitleaks/releases/download/v8.30.1/gitleaks_8.30.1_windows_x64.zip"
        urllib.request.urlretrieve(url, archive)
        with zipfile.ZipFile(archive) as zf:
            zf.extractall(tools_dir)
        return binary
    binary = tools_dir / "gitleaks"
    if binary.exists():
        return binary
    archive = tools_dir / "gitleaks.tar.gz"
    url = "https://github.com/gitleaks/gitleaks/releases/download/v8.30.1/gitleaks_8.30.1_linux_x64.tar.gz"
    urllib.request.urlretrieve(url, archive)
    with tarfile.open(archive) as tf:
        tf.extractall(tools_dir)
    binary.chmod(0o755)
    return binary


def strip_ansi(text):
    return re.sub(r"\x1b\[[0-9;]*m", "", text)
