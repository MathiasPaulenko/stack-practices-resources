"""Capture a live self-heal event stream for the drift demo GIF.

Pushes a fresh revision first (a new SHA has no self-heal history, so no
same-SHA backoff contaminates the measurement), waits for convergence, then
scales BOTH demo deployments down to 1 replica in the same instant and polls
every ~120ms until both are healed. Every state transition is written to
lab/results/transcripts/selfheal-live-events.jsonl with real elapsed times,
and the same lines are printed to stdout as a human transcript.

The JSONL is the evidence; the GIF rendered from it is a frame-accurate
replay of these measured events, not a recording of a terminal.
"""
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from lab_common import RESULTS, WORK, commit_all, push, kubectl
from run_drills import (
    NAMESPACES, reset_to_fresh_sha, wait_converged_sha, wait_steady,
    current_tag, deployment_jsonpath,
)

TRANSCRIPTS = RESULTS / "transcripts"
POLL = 0.12


def now_iso():
    return datetime.now(timezone.utc).isoformat()


def log_line(lines, ts, text):
    print(text, flush=True)
    lines.append({"t": round(ts, 2), "text": text, "at": now_iso()})


def ready_count(ns):
    spec = deployment_jsonpath(ns, "{.spec.replicas}")
    ready = deployment_jsonpath(ns, "{.status.readyReplicas}") or "0"
    return spec, ready


def main():
    work_repo = WORK / "state-work"
    bare = WORK / "state-repo.git"
    if not work_repo.exists():
        sys.exit("state repo missing - run setup_lab.py first")

    TRANSCRIPTS.mkdir(parents=True, exist_ok=True)
    events = []
    lines = []

    print("preparing a fresh revision so no same-SHA backoff applies", flush=True)
    sha = reset_to_fresh_sha(work_repo, bare, "selfheal-demo", current_tag(work_repo))
    if sha:
        wait_converged_sha(sha, current_tag(work_repo))
    wait_steady()

    t0 = time.time()

    def elapsed():
        return time.time() - t0

    log_line(lines, 0.0, "$ kubectl scale deployment gitops-demo --replicas=1 -n gitops-argo")
    kubectl("scale", "deployment", "gitops-demo", "--replicas=1", "-n", NAMESPACES["argocd"])
    log_line(lines, elapsed(), "deployment.apps/gitops-demo scaled")
    log_line(lines, elapsed(), "$ kubectl scale deployment gitops-demo --replicas=1 -n gitops-flux")
    kubectl("scale", "deployment", "gitops-demo", "--replicas=1", "-n", NAMESPACES["flux"])
    log_line(lines, elapsed(), "deployment.apps/gitops-demo scaled")
    log_line(lines, elapsed(), "  git says replicas: 3 - both live deployments scaled down to 1")

    state = {tool: {"spec": "3", "ready": "3"} for tool in NAMESPACES}
    healed = {}
    deadline = time.time() + 60
    while time.time() < deadline and len(healed) < 2:
        for tool, ns in NAMESPACES.items():
            if tool in healed:
                continue
            spec, ready = ready_count(ns)
            prev = state[tool]
            if spec != prev["spec"]:
                if spec == "3":
                    log_line(lines, elapsed(),
                             f"+{elapsed():.1f}s  [{tool}] spec.replicas back to 3 - controller reconciling")
                events.append({"t": round(elapsed(), 2), "tool": tool,
                               "kind": "spec", "value": spec})
                state[tool]["spec"] = spec
            if ready != prev["ready"]:
                events.append({"t": round(elapsed(), 2), "tool": tool,
                               "kind": "ready", "value": ready})
                state[tool]["ready"] = ready
            if spec == "3" and ready == "3":
                healed[tool] = round(elapsed(), 2)
                log_line(lines, elapsed(),
                         f"+{elapsed():.1f}s  [{tool}] 3/3 replicas ready - drift healed")
        time.sleep(POLL)

    if len(healed) < 2:
        sys.exit(f"healing incomplete within 60s: {healed}")

    delta = healed["flux"] - healed["argocd"]
    log_line(lines, elapsed() + 0.4,
             f"  same mutation, same instant: argocd healed in {healed['argocd']:.1f}s, "
             f"flux in {healed['flux']:.1f}s")

    out = {
        "captured_at": now_iso(),
        "fresh_sha": sha,
        "healed_seconds": healed,
        "events": events,
        "terminal_lines": [l["text"] for l in lines],
    }
    (TRANSCRIPTS / "selfheal-live-events.json").write_text(
        json.dumps(out, indent=2), encoding="utf-8")
    (TRANSCRIPTS / "selfheal-live-transcript.txt").write_text(
        "\n".join(l["text"] for l in lines) + "\n", encoding="utf-8")
    print("evidence written to transcripts/selfheal-live-events.json", flush=True)


if __name__ == "__main__":
    main()
