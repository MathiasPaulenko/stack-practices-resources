"""Capture the Argo CD UI during same-SHA sync suppression.

Reproduces the suppression state the way the repeated-mutation drill does -
several manual `kubectl scale` mutations in a short window against the same
commit SHA - and photographs what an operator actually sees in the Argo CD
web UI while automated sync refuses to correct the drift: the application
stuck OutOfSync, automated sync still enabled, no sync operation running.

The suppressed window is ephemeral (the backoff eventually retries), so the
browser session is opened and logged in BEFORE the mutations start; the
screenshot fires the moment the stuck state is observed.

Requires: the live lab, python playwright (`pip install playwright` and a
chromium build). Writes PNG captures into lab/results/captures/. Read-only
against git; the only mutations are the kubectl scale drills, whose desired
state never changes - the last correction heals the deployment back.
"""
import base64
import subprocess
import time
from pathlib import Path

from lab_common import CONTEXT, kubectl

CAPTURES = Path(__file__).resolve().parent.parent / "results" / "captures"
LOCAL_PORT = 18443
NS = "gitops-argo"


def log(msg):
    print(msg, flush=True)


def desired_replicas():
    proc = kubectl("get", "deployment", "gitops-demo", "-n", NS,
                   "-o", "jsonpath={.spec.replicas}", check=False)
    return proc.stdout.strip()


def app_sync():
    proc = kubectl("get", "application", "gitops-demo", "-n", "argocd",
                   "-o", "jsonpath={.status.sync.status}", check=False)
    return proc.stdout.strip()


def admin_password():
    proc = kubectl("get", "secret", "argocd-initial-admin-secret", "-n", "argocd",
                   "-o", "jsonpath={.data.password}", check=False)
    return base64.b64decode(proc.stdout.strip()).decode()


def main():
    from playwright.sync_api import sync_playwright

    CAPTURES.mkdir(exist_ok=True)
    pf = subprocess.Popen(
        ["kubectl", "--context", CONTEXT, "port-forward", "svc/argocd-server",
         f"{LOCAL_PORT}:443", "-n", "argocd"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        time.sleep(4)
        url = f"https://localhost:{LOCAL_PORT}"
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(viewport={"width": 1360, "height": 860},
                                    ignore_https_errors=True)
            page.goto(url, timeout=20000)
            page.fill('input[name="username"]', "admin")
            page.fill('input[name="password"]', admin_password())
            page.click('button[type="submit"]')
            page.wait_for_url("**/applications**", timeout=20000)
            page.goto(f"{url}/applications/gitops-demo?view=tree", timeout=20000)
            page.wait_for_timeout(5000)
            log("browser ready on the application view - starting mutations")

            stuck_since = None
            captured = False
            mutations = 0
            deadline = time.time() + 480
            while time.time() < deadline and not captured:
                kubectl("scale", "deployment", "gitops-demo", "--replicas=1", "-n", NS)
                mutations += 1
                time.sleep(13)
                spec, sync = desired_replicas(), app_sync()
                log(f"  mutation {mutations}: spec {spec}, app {sync}")
                if spec == "1" and sync == "OutOfSync":
                    if stuck_since is None:
                        stuck_since = time.time()
                    elif time.time() - stuck_since > 20:
                        log("stuck OutOfSync for 20s+ with automated sync on - capturing")
                        page.wait_for_timeout(1500)
                        out = CAPTURES / "argocd-ui-suppressed-outofsync.png"
                        page.screenshot(path=str(out))
                        log(f"captured {out.name}")
                        captured = True
                        break
                else:
                    stuck_since = None
            browser.close()
            if not captured:
                raise SystemExit("suppression window never stabilized - capture skipped")
    finally:
        pf.terminate()
    log("done - desired state untouched; the last mutation heals on its own")


if __name__ == "__main__":
    main()
