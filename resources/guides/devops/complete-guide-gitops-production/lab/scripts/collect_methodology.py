"""Collect version and configuration facts into results/methodology.json.

measuredAt is stamped once, on first creation, and never overwritten on
re-runs - it records when the dataset was measured, not when the file was
regenerated.
"""
import json
import re
import sys
from datetime import datetime, timezone

from lab_common import (
    ARGOCD_JITTER, ARGOCD_RECONCILE, ARGOCD_VERSION, FLUX_INTERVAL,
    FLUX_VERSION, KIND_NODE_IMAGE, RESULTS, kubectl, run,
)


def image_tag(namespace, substring):
    out = kubectl(
        "get", "pods", "-n", namespace,
        "-o", "jsonpath={range .items[*]}{.spec.containers[*].image}{\"\\n\"}{end}",
    )
    for image in sorted(set(out.stdout.split())):
        if substring in image:
            return image
    return None


def main():
    RESULTS.mkdir(exist_ok=True)
    path = RESULTS / "methodology.json"
    existing = {}
    if path.exists():
        existing = json.loads(path.read_text(encoding="utf-8"))

    node = kubectl("get", "nodes", "-o",
                   "jsonpath={.items[0].status.nodeInfo.kubeletVersion}").stdout.strip()

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    keep_existing_date = existing.get("measuredAt") and "--new-measurement" not in sys.argv
    data = {
        "measuredAt": existing.get("measuredAt") if keep_existing_date else today,
        "environment": {
            "cluster": "kind (Kubernetes-in-Docker), single control-plane node, Docker Desktop on Windows 11",
            "kubernetes": node,
            "nodeImage": KIND_NODE_IMAGE,
            "argocd": image_tag("argocd", "argoproj/argocd") or f"quay.io/argoproj/argocd:{ARGOCD_VERSION}",
            "fluxcdDistribution": FLUX_VERSION,
            "fluxControllers": {
                "source": image_tag("flux-system", "source-controller"),
                "kustomize": image_tag("flux-system", "kustomize-controller"),
            },
            "measurementNote": (
                "correction times are observed through kubectl probes from the host "
                "(POLL=0.4s between rounds); small values are upper bounds - a recorded "
                "0.1s means 'healed by the time the first probe returned'. The "
                "quantization is identical for both controllers, so the comparison "
                "is unaffected"
            ),
        },
        "controllerTuning": {
            "argocd": {
                "timeout.reconciliation": ARGOCD_RECONCILE,
                "timeout.reconciliation.jitter": ARGOCD_JITTER,
                "defaults": "120s + up to 60s jitter",
                "selfHeal": {
                    "controller.self.heal.timeout.seconds": "0 (v3.6 default)",
                    "controller.self.heal.backoff.timeout.seconds": "2 (v3.6 default)",
                    "controller.self.heal.backoff.factor": "3 (v3.6 default)",
                    "controller.self.heal.backoff.cap.seconds": "300 (v3.6 default)",
                    "note": "the lab did not tune self-heal backoff; the repeated-mutation drill observes these defaults"
                }
            },
            "flux": {
                "gitRepository.interval": FLUX_INTERVAL,
                "kustomization.interval": FLUX_INTERVAL,
                "defaults": "1m for both in the flux install defaults",
            },
            "note": (
                "Both controllers were set to a 10s poll/reconcile cadence so the "
                "comparison isolates pipeline behavior instead of default intervals. "
                "Absolute numbers move with the interval; the shape of the difference does not."
            ),
        },
        "workload": {
            "image": "gitops-demo-app (python http server, /health endpoint)",
            "replicas": 3,
            "progressDeadlineSeconds": 30,
            "versions": {
                "1.0.0": "healthy", "1.1.0": "healthy",
                "1.2.0": "readiness probe always fails (the bad release)",
            },
        },
        "limits": [
            "kind does not reproduce cloud networking, admission webhooks of managed Kubernetes, or real scale",
            "a single small cluster; no controller CPU/memory pressure",
            "the in-cluster git server is close to the controllers, so fetch latency is lower than against GitHub/GitLab",
            "drill iterations share one cluster; running both controllers side by side shares conditions but can also share API-server/host noise",
            "the repeated-mutation drill intentionally violates iteration independence to expose same-SHA suppression; corrections can overlap and rows mark that explicitly",
            "the redis secrets drill uses plaintext already committed in git; it does not reproduce the plugin-injection path, which is a stronger exposure documented by Argo CD",
        ],
    }
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print(f"methodology written, measuredAt={data['measuredAt']}")


if __name__ == "__main__":
    main()
