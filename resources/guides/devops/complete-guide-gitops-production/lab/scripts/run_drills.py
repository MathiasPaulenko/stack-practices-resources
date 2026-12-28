"""Run the measured GitOps drills and write the dataset into lab/results/.

Drills:
  1. drift/self-heal  - scale the live deployment away from desired state,
     measure seconds until each controller restores spec.replicas=3.
  2. commit-to-converge - flip the image tag in git, measure from push until
     the controller detects the commit and until the new version is ready.
  3. rollback - push a release whose readiness probe always fails, record how
     each controller surfaces the failure, then git-revert and measure recovery.

Polling resolution is ~0.5s per target from the host; both tools are measured
in the same loop so cluster conditions are shared. All timestamps are UTC.
"""
import csv
import json
import re
import sys
import time
from datetime import datetime, timezone

from lab_common import (
    RESULTS, WORK, commit_all, git, jsonpath, kubectl, push, wait_until,
)

NAMESPACES = {"argocd": "gitops-argo", "flux": "gitops-flux"}
POLL = 0.4


def now():
    return datetime.now(timezone.utc).isoformat()


def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def deployment_jsonpath(ns, path):
    return jsonpath("deployment", "gitops-demo", ns, path, check=False)


def workload_ready(ns, tag=None):
    spec = deployment_jsonpath(ns, "{.spec.replicas}")
    ready = deployment_jsonpath(ns, "{.status.readyReplicas}") or "0"
    updated = deployment_jsonpath(ns, "{.status.updatedReplicas}") or "0"
    image = deployment_jsonpath(ns, "{.spec.template.spec.containers[0].image}")
    ok = spec == "3" and ready == "3" and updated == "3"
    if tag:
        ok = ok and image.endswith(f":{tag}")
    return ok


def argo_status():
    out = jsonpath(
        "application", "gitops-demo", "argocd",
        "{.status.sync.status}|{.status.health.status}|{.status.sync.revision}",
        check=False,
    )
    parts = out.split("|")
    return (parts + ["", "", ""])[:3]


def flux_status():
    ready = jsonpath(
        "kustomization", "gitops-demo", "flux-system",
        "{.status.conditions[?(@.type=='Ready')].status}", check=False,
    )
    rev = jsonpath(
        "kustomization", "gitops-demo", "flux-system",
        "{.status.lastAppliedRevision}", check=False,
    )
    reason = jsonpath(
        "kustomization", "gitops-demo", "flux-system",
        "{.status.conditions[?(@.type=='Ready')].reason}", check=False,
    )
    return ready, rev, reason


def wait_steady():
    wait_until(
        lambda: workload_ready(NAMESPACES["argocd"]) and workload_ready(NAMESPACES["flux"]),
        180, poll=2, description="both workloads steady at 3/3",
    )


def poll_targets(targets, timeout):
    """targets: {key: ([milestones], check_fn)}; check_fn(ms) -> bool.

    Returns {key: {milestone: seconds or None}}.
    """
    results = {key: {} for key in targets}
    pending_ms = {(key, ms) for key in targets for ms in targets[key][0]}
    t0 = time.time()
    while pending_ms and time.time() - t0 < timeout:
        for key, ms in list(pending_ms):
            if targets[key][1](ms):
                results[key][ms] = round(time.time() - t0, 2)
                pending_ms.discard((key, ms))
        if pending_ms:
            time.sleep(POLL)
    for key, ms in pending_ms:
        results[key][ms] = None
    return results


def reset_to_fresh_sha(work_repo, bare, iteration, tag):
    """Push a trivial commit so each drift measurement starts from a revision
    with no sync history - Argo CD suppresses repeated same-SHA syncs, and this
    mirrors production where drift happens on a stable deployed revision."""
    for side in ("argocd", "flux"):
        dep = work_repo / "apps" / side / "deployment.yaml"
        text = dep.read_text(encoding="utf-8")
        marker = "# drill-iteration:"
        lines = [l for l in text.splitlines() if not l.startswith(marker)]
        lines.append(f"{marker} {iteration}")
        dep.write_text("\n".join(lines) + "\n", encoding="utf-8")
    sha = commit_all(work_repo, f"drift drill iteration {iteration} baseline")
    if sha:
        push(work_repo, bare)
    return sha


def wait_converged_sha(sha, tag, timeout=120):
    deadline = time.time() + timeout
    while time.time() < deadline:
        sync, health, rev = argo_status()
        ready, frev, _ = flux_status()
        argo_ok = rev == sha and health == "Healthy" and workload_ready(NAMESPACES["argocd"], tag)
        flux_ok = sha in frev and ready == "True" and workload_ready(NAMESPACES["flux"], tag)
        if argo_ok and flux_ok:
            return True
        time.sleep(1.5)
    raise TimeoutError("controllers did not converge on baseline commit")


def drill_drift(work_repo, bare, iterations, csv_path):
    log(f"drift drill: {iterations} iterations per tool (fresh revision per iteration)")
    rows = []
    tag = current_tag(work_repo)
    for i in range(1, iterations + 1):
        sha = reset_to_fresh_sha(work_repo, bare, i, tag)
        if sha:
            wait_converged_sha(sha, tag)
        wait_steady()
        time.sleep(8)  # let the self-heal timeout clear after the converging sync
        for ns in NAMESPACES.values():
            kubectl("scale", "deployment", "gitops-demo", "--replicas=1", "-n", ns)
        t0 = time.time()
        stamp = now()
        results = {}
        pending = dict(NAMESPACES)
        while pending and time.time() - t0 < 120:
            for tool, ns in list(pending.items()):
                if deployment_jsonpath(ns, "{.spec.replicas}") == "3":
                    results[tool] = round(time.time() - t0, 2)
                    del pending[tool]
            if pending:
                time.sleep(POLL)
        for tool in NAMESPACES:
            row = {
                "tool": tool, "iteration": i, "mutated_at": stamp,
                "seconds": results.get(tool),
            }
            rows.append(row)
            append_csv(csv_path, row, ["tool", "iteration", "mutated_at", "seconds"])
        log(f"  iteration {i}: " + ", ".join(
            f"{t}={results.get(t)}s" for t in NAMESPACES))
    return rows


def set_image_tag(work_repo, tag):
    for side in ("argocd", "flux"):
        dep = work_repo / "apps" / side / "deployment.yaml"
        text = dep.read_text(encoding="utf-8")
        text = re.sub(r"gitops-demo-app:[0-9.]+", f"gitops-demo-app:{tag}", text)
        dep.write_text(text, encoding="utf-8")


def current_tag(work_repo):
    text = (work_repo / "apps" / "argocd" / "deployment.yaml").read_text(encoding="utf-8")
    return re.search(r"gitops-demo-app:([0-9.]+)", text).group(1)


def drill_commit(work_repo, bare, iterations):
    log(f"commit-to-converge drill: {iterations} iterations")
    rows = []
    for i in range(1, iterations + 1):
        wait_steady()
        tag = "1.1.0" if current_tag(work_repo) == "1.0.0" else "1.0.0"
        set_image_tag(work_repo, tag)
        sha = commit_all(work_repo, f"release {tag} iteration {i}")
        push(work_repo, bare)
        stamp = now()

        def argo_check(ms):
            sync, health, rev = argo_status()
            if ms == "detected":
                return rev == sha
            return workload_ready(NAMESPACES["argocd"], tag) and health == "Healthy"

        def flux_check(ms):
            ready, rev, _ = flux_status()
            if ms == "detected":
                return sha in rev
            return workload_ready(NAMESPACES["flux"], tag) and ready == "True"

        targets = {
            "argocd": (["detected", "converged"], argo_check),
            "flux": (["detected", "converged"], flux_check),
        }
        results = poll_targets(targets, 180)
        for tool in NAMESPACES:
            rows.append({
                "tool": tool, "iteration": i, "commit_sha": sha, "target_tag": tag,
                "pushed_at": stamp,
                "detected_seconds": results[tool]["detected"],
                "converged_seconds": results[tool]["converged"],
            })
        log(f"  iteration {i} (-> {tag}): " + ", ".join(
            f"{t} det={results[t]['detected']}s conv={results[t]['converged']}s"
            for t in NAMESPACES))
    return rows


def drill_rollback(work_repo, bare, transcripts):
    log("rollback drill: pushing bad release 1.2.0")
    wait_steady()
    baseline_tag = current_tag(work_repo)
    set_image_tag(work_repo, "1.2.0")
    bad_sha = commit_all(work_repo, "release 1.2.0 (readiness always fails)")
    push(work_repo, bare)
    stamp = now()

    def argo_check(ms):
        sync, health, rev = argo_status()
        if ms == "applied":
            return rev == bad_sha
        if ms == "degraded":
            return health == "Degraded"
        return False

    def flux_check(ms):
        ready, rev, reason = flux_status()
        if ms == "applied":
            return bad_sha in rev
        if ms == "degraded":
            return ready == "False"
        return False

    targets = {
        "argocd": (["applied", "degraded"], argo_check),
        "flux": (["applied", "degraded"], flux_check),
    }
    results = poll_targets(targets, 300)
    timeline = {
        "bad_commit_sha": bad_sha,
        "pushed_at": stamp,
        "phases": {"bad_release": results},
    }

    for tool, ns in NAMESPACES.items():
        pods = kubectl("get", "pods", "-n", ns, "-o", "wide", check=False).stdout
        (transcripts / f"rollback-pods-{tool}.txt").write_text(
            f"# pod state after bad release applied (tool={tool})\n" + pods,
            encoding="utf-8")

    dep = kubectl("get", "deployment", "gitops-demo", "-n", NAMESPACES["argocd"],
                  "-o", "yaml", check=False).stdout
    conds = [line for line in dep.splitlines()
             if "Progressing" in line or "reason" in line or "message" in line]
    (transcripts / "rollback-deployment-conditions.txt").write_text(
        "# deployment conditions during stalled rollout\n" + "\n".join(conds),
        encoding="utf-8")

    log("  bad release: " + ", ".join(
        f"{t} applied={results[t]['applied']}s degraded={results[t]['degraded']}s"
        for t in NAMESPACES))

    log("rollback drill: git revert of the bad release")
    git(["revert", "--no-edit", "HEAD"], cwd=work_repo)
    revert_sha = git(["rev-parse", "HEAD"], cwd=work_repo).stdout.strip()
    push(work_repo, bare)
    stamp_revert = now()

    def argo_check2(ms):
        sync, health, rev = argo_status()
        if ms == "detected":
            return rev == revert_sha
        return workload_ready(NAMESPACES["argocd"], baseline_tag) and health == "Healthy"

    def flux_check2(ms):
        ready, rev, _ = flux_status()
        if ms == "detected":
            return revert_sha in rev
        return workload_ready(NAMESPACES["flux"], baseline_tag) and ready == "True"

    targets2 = {
        "argocd": (["detected", "recovered"], argo_check2),
        "flux": (["detected", "recovered"], flux_check2),
    }
    results2 = poll_targets(targets2, 300)
    timeline["revert_commit_sha"] = revert_sha
    timeline["reverted_at"] = stamp_revert
    timeline["phases"]["revert"] = results2
    log("  revert: " + ", ".join(
        f"{t} det={results2[t]['detected']}s recovered={results2[t]['recovered']}s"
        for t in NAMESPACES))
    return timeline


def write_csv(path, rows, fieldnames):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def append_csv(path, row, fieldnames):
    write_header = not path.exists()
    with open(path, "a", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        if write_header:
            writer.writeheader()
        writer.writerow(row)


def main():
    RESULTS.mkdir(exist_ok=True)
    transcripts = RESULTS / "transcripts"
    transcripts.mkdir(exist_ok=True)
    work_repo = WORK / "state-work"
    bare = WORK / "state-repo.git"
    if not work_repo.exists() or not bare.exists():
        sys.exit("state repo missing - run setup_lab.py first")

    drift_csv = RESULTS / "drift.csv"
    if drift_csv.exists():
        drift_csv.unlink()
    drill_drift(work_repo, bare, iterations=8, csv_path=drift_csv)

    commit_rows = drill_commit(work_repo, bare, iterations=6)
    write_csv(RESULTS / "commit-to-converge.csv", commit_rows,
              ["tool", "iteration", "commit_sha", "target_tag", "pushed_at",
               "detected_seconds", "converged_seconds"])

    timeline = drill_rollback(work_repo, bare, transcripts)
    (RESULTS / "rollback-timeline.json").write_text(
        json.dumps(timeline, indent=2), encoding="utf-8")

    log("drills finished")


if __name__ == "__main__":
    main()
