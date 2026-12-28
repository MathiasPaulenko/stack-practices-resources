"""Shared helpers for the GitOps production lab harness."""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

LAB_ROOT = Path(__file__).resolve().parent.parent
WORK = LAB_ROOT / ".work"
BIN = WORK / "bin"
RESULTS = LAB_ROOT / "results"
CLUSTER = "gitops-production-lab"
CONTEXT = f"kind-{CLUSTER}"
KIND_NODE_IMAGE = "kindest/node:v1.37.0"
ARGOCD_VERSION = "v3.6.7"
ARGOCD_MANIFEST = (
    f"https://raw.githubusercontent.com/argoproj/argo-cd/{ARGOCD_VERSION}/manifests/install.yaml"
)
FLUX_VERSION = "v2.10.2"
ARGOCD_RECONCILE = "10s"
ARGOCD_JITTER = "0s"
FLUX_INTERVAL = "10s"
REPO_CONTAINER = "gitops-state-githttp"
REPO_PORT = 8765


def run(cmd, check=True, cwd=None, capture=True, env=None):
    proc = subprocess.run(
        [str(c) for c in cmd],
        cwd=cwd,
        capture_output=capture,
        text=True,
        env=env,
    )
    if check and proc.returncode != 0:
        raise RuntimeError(
            f"command failed ({proc.returncode}): {' '.join(str(c) for c in cmd)}\n"
            f"stdout: {proc.stdout[-2000:] if proc.stdout else ''}\n"
            f"stderr: {proc.stderr[-2000:] if proc.stderr else ''}"
        )
    return proc


def binary(name):
    found = shutil.which(name)
    if found:
        return found
    exe = BIN / (name + (".exe" if os.name == "nt" else ""))
    if exe.exists():
        return str(exe)
    raise RuntimeError(
        f"{name} not found in PATH or {BIN}. Install it or drop the binary there."
    )


def kubectl(*args, check=True):
    return run(["kubectl", "--context", CONTEXT, *args], check=check)


def jsonpath(resource, name, namespace, path, check=True):
    proc = kubectl(
        "get", resource, name, "-n", namespace, "-o", f"jsonpath={path}", check=check
    )
    return proc.stdout.strip()


def docker_ip(container):
    proc = run(
        ["docker", "inspect", container, "--format",
         "{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}"]
    )
    return proc.stdout.strip()


def wait_until(fn, timeout, poll=1.0, description="condition"):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if fn():
            return True
        time.sleep(poll)
    raise TimeoutError(f"timed out waiting for {description}")


def git(cmd_args, cwd, check=True):
    return run(["git", *cmd_args], cwd=cwd, check=check)


def commit_all(work_repo, message):
    git(["add", "."], cwd=work_repo)
    proc = git(
        ["-c", "user.name=GitOps Lab", "-c", "user.email=lab@example.invalid",
         "commit", "-m", message],
        cwd=work_repo,
        check=False,
    )
    if proc.returncode != 0 and "nothing to commit" in (proc.stdout + proc.stderr):
        return None
    if proc.returncode != 0:
        raise RuntimeError(f"git commit failed: {proc.stderr}")
    return git(["rev-parse", "HEAD"], cwd=work_repo).stdout.strip()


def push(work_repo, bare_repo):
    git(["push", str(bare_repo), "main:main"], cwd=work_repo)
