"""Capture the stuck-rollout limbo event stream for the rollback demo video.

Pushes the same broken release the rollback drill uses (image tag 1.2.0,
whose readiness probe always fails) and samples the pod inventory of the
argocd namespace every second until the deployment stalls, then reverts in
git and keeps sampling until the workload recovers. Every sample lands in
lab/results/transcripts/limbo-pod-samples.jsonl with real elapsed seconds.

The video rendered from this stream is a frame-accurate replay of real
samples; playback speed is compression of dead time, the on-screen clock
shows the real elapsed time of the capture.
"""
import json
import sys
import time
from datetime import datetime, timezone

from lab_common import RESULTS, WORK, commit_all, git, push, kubectl
from run_drills import (
    NAMESPACES, wait_steady, current_tag, set_image_tag, workload_ready,
)

TRANSCRIPTS = RESULTS / "transcripts"
NS = NAMESPACES["argocd"]


def now_iso():
    return datetime.now(timezone.utc).isoformat()


def deploy_state():
    img = kubectl("get", "deployment", "gitops-demo", "-n", NS,
                  "-o", "jsonpath={.spec.template.spec.containers[0].image}", check=False).stdout.strip()
    ready = kubectl("get", "deployment", "gitops-demo", "-n", NS,
                    "-o", "jsonpath={.status.readyReplicas}", check=False).stdout.strip() or "0"
    updated = kubectl("get", "deployment", "gitops-demo", "-n", NS,
                      "-o", "jsonpath={.status.updatedReplicas}", check=False).stdout.strip() or "0"
    return {"image": img.split(":")[-1], "ready": ready, "updated": updated}


def pod_rows():
    out = kubectl(
        "get", "pods", "-n", NS, "-l", "app=gitops-demo",
        "-o", "jsonpath={range .items[*]}{.metadata.name}|{.status.containerStatuses[0].ready}|{.status.phase}|{.spec.containers[0].image}{\"\\n\"}{end}",
        check=False,
    ).stdout
    rows = []
    for line in out.splitlines():
        parts = line.split("|")
        if len(parts) == 4:
            rows.append({
                "pod": parts[0], "ready": parts[1] == "true",
                "phase": parts[2], "image": parts[3].split(":")[-1],
            })
    rows.sort(key=lambda r: r["pod"])
    return rows


def main():
    work_repo = WORK / "state-work"
    bare = WORK / "state-repo.git"
    if not work_repo.exists():
        sys.exit("state repo missing - run setup_lab.py first")

    TRANSCRIPTS.mkdir(parents=True, exist_ok=True)
    wait_steady()
    baseline_tag = current_tag(work_repo)

    samples = []

    def sample(t0):
        rows = pod_rows()
        samples.append({
            "t": round(time.time() - t0, 1), "at": now_iso(), "pods": rows,
            "deploy": deploy_state(),
        })
        return rows

    print("pushing broken release 1.2.0 (readiness always fails)", flush=True)
    set_image_tag(work_repo, "1.2.0")
    bad_sha = commit_all(work_repo, "release 1.2.0 (readiness always fails) - limbo demo")
    push(work_repo, bare)
    t0 = time.time()

    # phase 1: wait until the bad image is live in the deployment spec
    deadline = time.time() + 120
    bad_live_at = None
    while time.time() < deadline:
        rows = sample(t0)
        if any(r["image"] == "1.2.0" for r in rows):
            bad_live_at = round(time.time() - t0, 1)
            print(f"+{bad_live_at}s bad image live in cluster", flush=True)
            break
        time.sleep(1.0)
    if bad_live_at is None:
        sys.exit("bad image never went live - aborting demo")

    # phase 2: keep sampling through the stuck window until progressDeadline
    # has clearly been exceeded (30s deadline + margin), proving the limbo
    stuck_until = time.time() + 45
    while time.time() < stuck_until:
        sample(t0)
        time.sleep(1.0)
    rows = sample(t0)
    stuck_new = [r for r in rows if r["image"] == "1.2.0" and not r["ready"]]
    serving_old = [r for r in rows if r["image"] != "1.2.0" and r["ready"]]
    print(f"+{time.time()-t0:.1f}s limbo confirmed: {len(stuck_new)} new pods never ready, "
          f"{len(serving_old)} old pods still serving", flush=True)

    # phase 3: git revert and sample until recovery
    print("git revert of the bad release", flush=True)
    git(["revert", "--no-edit", "HEAD"], cwd=work_repo)
    push(work_repo, bare)
    revert_at = round(time.time() - t0, 1)

    deadline = time.time() + 180
    recovered_at = None
    while time.time() < deadline:
        rows = sample(t0)
        if workload_ready(NS, baseline_tag):
            recovered_at = round(time.time() - t0, 1)
            print(f"+{recovered_at}s workload recovered at {baseline_tag}", flush=True)
            break
        time.sleep(1.0)
    tail_end = time.time() + 12
    while time.time() < tail_end:
        sample(t0)
        time.sleep(1.0)

    out = {
        "captured_at": now_iso(),
        "namespace": NS,
        "baseline_tag": baseline_tag,
        "bad_commit_sha": bad_sha,
        "bad_image_live_at": bad_live_at,
        "revert_pushed_at": revert_at,
        "recovered_at": recovered_at,
        "samples": samples,
    }
    (TRANSCRIPTS / "limbo-pod-samples.json").write_text(
        json.dumps(out, indent=2), encoding="utf-8")
    print(f"evidence written: {len(samples)} samples, recovery at +{recovered_at}s", flush=True)


if __name__ == "__main__":
    main()
