"""Create the local GitOps production lab: kind cluster, Argo CD, Flux,
a smart-HTTP Git server and the demo workload.

Idempotent: existing pieces are reused. Tested on Windows 11 with Docker
Desktop; everything runs through the docker/kubectl/flux CLIs so Linux and
macOS should behave the same.
"""
import shutil
import subprocess
import sys
import time
from pathlib import Path

from lab_common import (
    ARGOCD_MANIFEST, ARGOCD_RECONCILE, ARGOCD_JITTER, BIN, CLUSTER, CONTEXT,
    KIND_NODE_IMAGE, LAB_ROOT, REPO_CONTAINER, REPO_PORT, WORK, binary,
    commit_all, docker_ip, git, kubectl, push, run, wait_until,
)

APP_VERSIONS = ["1.0.0", "1.1.0", "1.2.0"]


def ensure_cluster():
    kind = binary("kind")
    clusters = run([kind, "get", "clusters"]).stdout.split()
    if CLUSTER not in clusters:
        print(f"creating kind cluster {CLUSTER} with {KIND_NODE_IMAGE}")
        run([kind, "create", "cluster", "--name", CLUSTER, "--image", KIND_NODE_IMAGE])
    else:
        print(f"kind cluster {CLUSTER} already exists, reusing")


def ensure_argocd():
    proc = kubectl("get", "namespace", "argocd", check=False)
    if proc.returncode != 0:
        print("installing Argo CD pinned manifest")
        kubectl("create", "namespace", "argocd")
        kubectl(
            "-n", "argocd", "apply", "--server-side", "--force-conflicts",
            "-f", ARGOCD_MANIFEST,
        )
    else:
        print("argocd namespace already exists, reusing")
    patch = (
        '{"data":{"timeout.reconciliation":"%s","timeout.reconciliation.jitter":"%s"}}'
        % (ARGOCD_RECONCILE, ARGOCD_JITTER)
    )
    kubectl("-n", "argocd", "patch", "configmap", "argocd-cm", "--type", "merge", "-p", patch)
    print(f"argocd-cm: reconcile={ARGOCD_RECONCILE} jitter={ARGOCD_JITTER}")
    kubectl("-n", "argocd", "rollout", "restart", "statefulset/argocd-application-controller")
    kubectl("-n", "argocd", "rollout", "restart", "deployment/argocd-repo-server")


def ensure_flux():
    flux = binary("flux")
    proc = kubectl("get", "namespace", "flux-system", check=False)
    if proc.returncode != 0:
        print("installing Flux")
        run([flux, "install", "--context", CONTEXT])
    else:
        print("flux-system namespace already exists, reusing")


def ensure_images():
    print("building demo app and git server images")
    app = LAB_ROOT / "app"
    for version in APP_VERSIONS:
        args = ["docker", "build", "-q", "-t", f"gitops-demo-app:{version}",
                "--build-arg", f"APP_VERSION={version}"]
        if version == "1.2.0":
            args += ["--build-arg", "APP_HEALTHY=false"]
        args.append(str(app))
        run(args)
    run(["docker", "build", "-q", "-t", "gitops-smart-http:1.0.0", str(LAB_ROOT / "git-http")])
    kind = binary("kind")
    print("loading demo images into kind (this can take a minute)")
    run([kind, "load", "docker-image", *[f"gitops-demo-app:{v}" for v in APP_VERSIONS],
         "--name", CLUSTER])


def ensure_state_repo():
    work_repo = WORK / "state-work"
    bare = WORK / "state-repo.git"
    if bare.exists():
        print("state repo already exists, reusing (delete lab/.work to reset)")
        return work_repo, bare
    if work_repo.exists():
        shutil.rmtree(work_repo)
    shutil.copytree(LAB_ROOT / "desired-state", work_repo)
    git(["init", "-b", "main"], cwd=work_repo)
    commit_all(work_repo, "initial desired state")
    git(["clone", "--bare", str(work_repo), str(bare)], cwd=WORK)
    print("state repo initialised")
    return work_repo, bare


def ensure_git_server(bare):
    mounts = run(
        ["docker", "inspect", REPO_CONTAINER, "--format",
         "{{range .Mounts}}{{println .Source .Destination}}{{end}}"],
        check=False,
    )
    expected_dst = "/git/state-repo.git"
    ok = mounts.returncode == 0 and any(
        line.split()[-1] == expected_dst and line.split()[0].replace("/", "\\").lower()
        == str(bare).replace("/", "\\").lower()
        for line in mounts.stdout.splitlines() if line.split()
    )
    running = run(
        ["docker", "ps", "-q", "--filter", f"name=^/{REPO_CONTAINER}$"], check=False
    )
    if not (ok and running.stdout.strip()):
        run(["docker", "rm", "-f", REPO_CONTAINER], check=False)
        mount = f"{bare}:/git/state-repo.git"
        run([
            "docker", "run", "-d", "--name", REPO_CONTAINER, "--network", "kind",
            "-v", mount, "gitops-smart-http:1.0.0",
        ])
        time.sleep(2)
    ip = docker_ip(REPO_CONTAINER)
    url = f"http://{ip}:{REPO_PORT}/state-repo.git"
    print(f"git server at {url}")
    return url


def apply_controllers(repo_url):
    for template, target in [
        ("argocd-application.tpl.yaml", "argocd-application.yaml"),
        ("flux-objects.tpl.yaml", "flux-objects.yaml"),
    ]:
        text = (LAB_ROOT / "controllers" / template).read_text(encoding="utf-8")
        out = WORK / target
        out.write_text(text.replace("{{GIT_REPO_URL}}", repo_url), encoding="utf-8")
        kubectl("apply", "-f", str(out))


def wait_for_convergence():
    print("waiting for both controllers to converge (up to 5 minutes)")

    def argo_ok():
        proc = kubectl(
            "get", "application", "gitops-demo", "-n", "argocd",
            "-o", "jsonpath={.status.sync.status}/{.status.health.status}", check=False,
        )
        return proc.returncode == 0 and proc.stdout.strip() == "Synced/Healthy"

    def flux_ok():
        proc = kubectl(
            "get", "kustomization", "gitops-demo", "-n", "flux-system",
            "-o", "jsonpath={.status.conditions[?(@.type==\"Ready\")].status}", check=False,
        )
        return proc.returncode == 0 and proc.stdout.strip() == "True"

    wait_until(argo_ok, 300, poll=5, description="Argo CD Synced/Healthy")
    print("argocd: Synced/Healthy")
    wait_until(flux_ok, 300, poll=5, description="Flux Ready")
    print("flux: Ready")


def main():
    WORK.mkdir(exist_ok=True)
    BIN.mkdir(parents=True, exist_ok=True)
    ensure_cluster()
    ensure_argocd()
    ensure_flux()
    ensure_images()
    work_repo, bare = ensure_state_repo()
    repo_url = ensure_git_server(bare)
    apply_controllers(repo_url)
    wait_for_convergence()
    print("lab ready: run python lab/scripts/run_drills.py next")


if __name__ == "__main__":
    main()
