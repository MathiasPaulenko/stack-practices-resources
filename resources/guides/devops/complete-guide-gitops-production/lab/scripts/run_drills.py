"""Run the measured GitOps drills and write the dataset into lab/results/.

Drills:
  1. repeated drift - mutate the same revision every few seconds and record
     correction behavior plus the Argo CD controller log. This intentionally
     exposes same-SHA self-heal backoff.
  2. isolated drift - push a fresh revision before each manual scale-out, then
     measure seconds until spec.replicas=3 is restored.
  3. commit-to-converge - flip the image tag in git and record externally
     visible milestones: controller revision status, live image update and
     workload readiness. The milestones are named after what is observable;
     they are not all controller-internal "detection" events.
  4. rollback - push a release whose readiness probe always fails, record how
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


def kubectl_time():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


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


def workload_image_matches(ns, tag):
    image = deployment_jsonpath(ns, "{.spec.template.spec.containers[0].image}")
    return image.endswith(f":{tag}")


def argo_status():
    out = jsonpath(
        "application", "gitops-demo", "argocd",
        "{.status.sync.status}|{.status.health.status}|{.status.sync.revision}|"
        "{.status.operationState.phase}|{.status.operationState.syncResult.revision}|"
        "{.status.operationState.startedAt}|{.status.operationState.finishedAt}",
        check=False,
    )
    parts = (out.split("|") + [""] * 7)[:7]
    return {
        "sync_status": parts[0],
        "health": parts[1],
        "sync_revision": parts[2],
        "operation_phase": parts[3],
        "operation_revision": parts[4],
        "operation_started": parts[5],
        "operation_finished": parts[6],
    }


def flux_status():
    artifact = jsonpath(
        "gitrepository", "gitops-state", "flux-system",
        "{.status.artifact.revision}", check=False,
    )
    attempted = jsonpath(
        "kustomization", "gitops-demo", "flux-system",
        "{.status.lastAttemptedRevision}", check=False,
    )
    applied = jsonpath(
        "kustomization", "gitops-demo", "flux-system",
        "{.status.lastAppliedRevision}", check=False,
    )
    ready = jsonpath(
        "kustomization", "gitops-demo", "flux-system",
        "{.status.conditions[?(@.type=='Ready')].status}", check=False,
    )
    reason = jsonpath(
        "kustomization", "gitops-demo", "flux-system",
        "{.status.conditions[?(@.type=='Ready')].reason}", check=False,
    )
    return {
        "artifact_revision": artifact,
        "last_attempted": attempted,
        "last_applied": applied,
        "ready": ready,
        "reason": reason,
    }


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
            try:
                hit = targets[key][1](ms)
            except Exception:
                hit = False
            if hit:
                results[key][ms] = round(time.time() - t0, 2)
                pending_ms.discard((key, ms))
        if pending_ms:
            time.sleep(POLL)
    for key, ms in pending_ms:
        results[key][ms] = None
    return results


def reset_to_fresh_sha(work_repo, bare, iteration, tag):
    """Push a trivial commit so each drift measurement starts from a revision
    with no sync history. A new revision starts a new Argo CD operation and
    resets the same-SHA self-heal backoff measured by the repeated drill."""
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


def wait_converged_sha(sha, tag, timeout=180):
    deadline = time.time() + timeout
    while time.time() < deadline:
        argo = argo_status()
        flux = flux_status()
        argo_ok = (
            argo["sync_revision"] == sha and argo["health"] == "Healthy"
            and workload_ready(NAMESPACES["argocd"], tag)
        )
        flux_ok = (
            sha in flux["last_applied"] and flux["ready"] == "True"
            and workload_ready(NAMESPACES["flux"], tag)
        )
        if argo_ok and flux_ok:
            return True
        time.sleep(1.5)
    raise TimeoutError("controllers did not converge on baseline commit")


def write_repeated_rows(path, rows):
    write_csv(path, rows, [
        "tool", "iteration", "mutated_at", "seconds", "overlapped", "note",
    ])


def drill_repeated_drift(transcripts, work_repo=None, bare=None, iterations=6, spacing=13.0, observe_after_last=120.0):
    """Mutate the same deployed revision repeatedly without waiting for the
    previous correction to finish. Rows record the first return to replicas=3
    after each mutation; overlapping mutations are marked explicitly."""
    log(f"repeated drift drill: {iterations} mutations every {spacing:g}s on the same revision")
    if work_repo is not None and bare is not None:
        # start from a revision with no self-heal history: the backoff counter is
        # keyed per commit SHA and does not decay, so reusing the current HEAD
        # would measure leftover state instead of the escalation ladder
        sha = reset_to_fresh_sha(work_repo, bare, "repeated", current_tag(work_repo))
        if sha:
            wait_converged_sha(sha, current_tag(work_repo))
    wait_steady()
    started_kubectl = kubectl_time()
    started_iso = now()
    all_mutations = []
    rows_by_key = {}
    active = []

    def poll_corrections():
        now_epoch = time.time()
        for item in active:
            for tool, ns in list(item["pending"].items()):
                if deployment_jsonpath(ns, "{.spec.replicas}") == "3":
                    elapsed = round(now_epoch - item["t0"], 2)
                    rows_by_key[(tool, item["iteration"])] = {
                        "tool": tool,
                        "iteration": item["iteration"],
                        "mutated_at": item["stamp"],
                        "seconds": elapsed,
                        "overlapped": "true" if item["overlap_on_correction"] else "false",
                        "note": "",
                    }
                    del item["pending"][tool]

    for iteration in range(1, iterations + 1):
        for item in active:
            if item["pending"]:
                item["overlap_on_correction"] = True
        for ns in NAMESPACES.values():
            kubectl("scale", "deployment", "gitops-demo", "--replicas=1", "-n", ns)
        item = {
            "iteration": iteration,
            "t0": time.time(),
            "stamp": now(),
            "pending": dict(NAMESPACES),
            "overlap_on_correction": False,
        }
        active.append(item)
        all_mutations.append(item)
        log(f"  mutation {iteration} at {item['stamp']}")
        deadline = time.time() + spacing
        while time.time() < deadline:
            poll_corrections()
            time.sleep(POLL)

    final_deadline = all_mutations[-1]["t0"] + observe_after_last
    while time.time() < final_deadline and any(item["pending"] for item in active):
        poll_corrections()
        time.sleep(POLL)
    poll_corrections()

    rows = []
    for item in all_mutations:
        for tool in NAMESPACES:
            key = (tool, item["iteration"])
            row = rows_by_key.get(key)
            if row is None:
                row = {
                    "tool": tool,
                    "iteration": item["iteration"],
                    "mutated_at": item["stamp"],
                    "seconds": "",
                    "overlapped": "true" if item["overlap_on_correction"] else "false",
                    "note": f"no correction within {observe_after_last:g}s of this mutation window",
                }
            rows.append(row)
        corrected = ", ".join(
            f"{tool}={rows_by_key.get((tool, item['iteration']), {}).get('seconds')}"
            for tool in NAMESPACES
        )
        log(f"  iteration {item['iteration']}: {corrected}")

    transcript = transcripts / "argocd-same-sha-backoff.txt"
    write_argocd_backoff_transcript(
        transcript, started_kubectl, started_iso, iterations, spacing, observe_after_last,
    )
    return rows


def write_argocd_backoff_transcript(path, since_time, started_iso, iterations, spacing, observe_after_last):
    proc = kubectl(
        "logs", "statefulset/argocd-application-controller", "-n", "argocd",
        "--since-time", since_time, check=False,
    )
    lines = []
    for raw in proc.stdout.splitlines():
        try:
            entry = json.loads(raw)
        except json.JSONDecodeError:
            continue
        msg = entry.get("msg", "")
        if entry.get("application") != "gitops-demo" and "already attempted sync" not in msg:
            continue
        if any(token in msg for token in (
            "already attempted sync", "Initiated automated sync", "Sync operation",
            "Partial sync operation", "Updated sync status", "Skipping auto-sync",
        )):
            lines.append(f"{entry.get('time', '')}  {msg}")

    header = [
        "# argocd-application-controller log excerpt - repeated-mutation drift drill",
        f"# drill started: {started_iso}",
        f"# mutations: {iterations}, spacing {spacing:g}s, final observation window {observe_after_last:g}s",
        "# lines are filtered to the gitops-demo application and formatted from the controller's JSON logs",
        "# the backoff values are operational evidence, not constants: controller.self.heal.backoff.* configures them",
        "",
    ]
    path.write_text("\n".join(header + lines) + "\n", encoding="utf-8")


def drill_drift(work_repo, bare, iterations, csv_path):
    log(f"isolated drift drill: {iterations} iterations per tool (fresh revision per iteration)")
    rows = []
    tag = current_tag(work_repo)
    for i in range(1, iterations + 1):
        sha = reset_to_fresh_sha(work_repo, bare, i, tag)
        if sha:
            wait_converged_sha(sha, tag)
        wait_steady()
        time.sleep(8)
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
            status = argo_status()
            if ms == "sync_revision":
                return status["sync_revision"] == sha
            if ms == "sync_started":
                return status["operation_revision"] == sha and bool(status["operation_started"])
            if ms == "sync_finished":
                return (
                    status["operation_revision"] == sha
                    and status["operation_phase"] in {"Succeeded", "Failed", "Error"}
                )
            if ms == "live_image":
                return workload_image_matches(NAMESPACES["argocd"], tag)
            return workload_ready(NAMESPACES["argocd"], tag) and status["health"] == "Healthy"

        def flux_check(ms):
            status = flux_status()
            if ms == "artifact_revision":
                return sha in status["artifact_revision"]
            if ms == "last_attempted":
                return sha in status["last_attempted"]
            if ms == "last_applied":
                return sha in status["last_applied"]
            if ms == "live_image":
                return workload_image_matches(NAMESPACES["flux"], tag)
            return workload_ready(NAMESPACES["flux"], tag) and status["ready"] == "True"

        targets = {
            "argocd": (
                ["sync_revision", "sync_started", "sync_finished", "live_image", "converged"],
                argo_check,
            ),
            "flux": (
                ["artifact_revision", "last_attempted", "last_applied", "live_image", "converged"],
                flux_check,
            ),
        }
        results = poll_targets(targets, 180)
        for tool in NAMESPACES:
            tool_results = results[tool]
            rows.append({
                "tool": tool,
                "iteration": i,
                "commit_sha": sha,
                "target_tag": tag,
                "pushed_at": stamp,
                "sync_revision_seconds": tool_results.get("sync_revision", ""),
                "sync_started_seconds": tool_results.get("sync_started", ""),
                "sync_finished_seconds": tool_results.get("sync_finished", ""),
                "artifact_revision_seconds": tool_results.get("artifact_revision", ""),
                "last_attempted_seconds": tool_results.get("last_attempted", ""),
                "last_applied_seconds": tool_results.get("last_applied", ""),
                "live_image_seconds": tool_results.get("live_image", ""),
                "converged_seconds": tool_results.get("converged", ""),
            })
        log(
            f"  iteration {i} (-> {tag}): "
            f"argo rev={results['argocd']['sync_revision']}s live={results['argocd']['live_image']}s "
            f"ready={results['argocd']['converged']}s; "
            f"flux artifact={results['flux']['artifact_revision']}s live={results['flux']['live_image']}s "
            f"ready={results['flux']['converged']}s"
        )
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
        status = argo_status()
        if ms == "applied":
            return workload_image_matches(NAMESPACES["argocd"], "1.2.0")
        if ms == "degraded":
            return status["health"] == "Degraded"
        return False

    def flux_check(ms):
        status = flux_status()
        if ms == "applied":
            return workload_image_matches(NAMESPACES["flux"], "1.2.0")
        if ms == "degraded":
            return status["ready"] == "False"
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
        status = argo_status()
        if ms == "revision_visible":
            return status["sync_revision"] == revert_sha
        return workload_ready(NAMESPACES["argocd"], baseline_tag) and status["health"] == "Healthy"

    def flux_check2(ms):
        status = flux_status()
        if ms == "revision_visible":
            return revert_sha in status["last_attempted"]
        return workload_ready(NAMESPACES["flux"], baseline_tag) and status["ready"] == "True"

    targets2 = {
        "argocd": (["revision_visible", "recovered"], argo_check2),
        "flux": (["revision_visible", "recovered"], flux_check2),
    }
    results2 = poll_targets(targets2, 300)
    timeline["revert_commit_sha"] = revert_sha
    timeline["reverted_at"] = stamp_revert
    timeline["phases"]["revert"] = results2
    log("  revert: " + ", ".join(
        f"{t} visible={results2[t]['revision_visible']}s recovered={results2[t]['recovered']}s"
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

    repeated_rows = drill_repeated_drift(transcripts, work_repo, bare)
    write_repeated_rows(RESULTS / "drift-repeated-mutations.csv", repeated_rows)

    drift_csv = RESULTS / "drift.csv"
    if drift_csv.exists():
        drift_csv.unlink()
    drill_drift(work_repo, bare, iterations=8, csv_path=drift_csv)

    commit_rows = drill_commit(work_repo, bare, iterations=6)
    write_csv(RESULTS / "commit-to-converge.csv", commit_rows, [
        "tool", "iteration", "commit_sha", "target_tag", "pushed_at",
        "sync_revision_seconds", "sync_started_seconds", "sync_finished_seconds",
        "artifact_revision_seconds", "last_attempted_seconds", "last_applied_seconds",
        "live_image_seconds", "converged_seconds",
    ])

    timeline = drill_rollback(work_repo, bare, transcripts)
    (RESULTS / "rollback-timeline.json").write_text(
        json.dumps(timeline, indent=2), encoding="utf-8")

    log("drills finished")


if __name__ == "__main__":
    main()
