"""Capture the Argo CD UI during same-SHA sync suppression.

Reproduces the suppression state the way the repeated-mutation drill does -
several manual `kubectl scale` mutations in a short window against the same
commit SHA - and photographs what an operator actually sees in the Argo CD
web UI while automated sync refuses to correct the drift: the application
stuck OutOfSync with the live deployment scaled down, automated sync still
enabled, no correction happening.

Timing lesson from two failed attempts: the suppression window starts narrow
(seconds) and only widens as the backoff escalates (2s x 3^n). This version
keeps mutating to drive the backoff up, watches for the drift persisting
uncorrected - a healthy controller corrects in under a second, so 8+ seconds
of uncorrected drift IS the suppression - and only then screenshots. Desktop
and mobile-crop captures are taken in the same session, a few seconds apart.

Requires: the live lab, python playwright. Writes PNG captures into
lab/results/captures/. Read-only against git; the only mutations are the
kubectl scale drills, whose desired state never changes - the last
correction heals the deployment back.
"""
import base64
import subprocess
import time
from pathlib import Path

from lab_common import CONTEXT, kubectl

CAPTURES = Path(__file__).resolve().parent.parent / "results" / "captures"
LOCAL_PORT = 18443
NS = "gitops-argo"


def crop_sync_card(desktop_png, out_png):
    """Derive the mobile variant from the desktop capture.

    Argo CD's sidebar never collapses, so a narrow viewport capture is useless;
    the mobile variant is a crop of the sync status card, which carries the
    whole story (OutOfSync + auto sync enabled). Box measured on the 1360x860
    deterministic viewport.
    """
    from PIL import Image
    img = Image.open(desktop_png)
    img.crop((382, 98, 382 + 370, 98 + 178)).save(out_png)


def log(msg):
    print(msg, flush=True)


def desired_replicas():
    proc = kubectl("get", "deployment", "gitops-demo", "-n", NS,
                   "-o", "jsonpath={.spec.replicas}", check=False)
    return proc.stdout.strip()


def live_ready():
    proc = kubectl("get", "deployment", "gitops-demo", "-n", NS,
                   "-o", "jsonpath={.status.readyReplicas}", check=False)
    return proc.stdout.strip() or "0"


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
            ctx = browser.new_context(viewport={"width": 1360, "height": 860},
                                      ignore_https_errors=True)
            page = ctx.new_page()
            page.goto(url, timeout=20000)
            page.fill('input[name="username"]', "admin")
            page.fill('input[name="password"]', admin_password())
            page.click('button[type="submit"]')
            page.wait_for_url("**/applications**", timeout=20000)
            page.goto(f"{url}/applications/gitops-demo?view=tree", timeout=20000)
            page.wait_for_timeout(5000)
            log("browser ready on the application view - escalating backoff with mutations")

            captured = False
            mutations = 0
            deadline = time.time() + 600
            while time.time() < deadline and not captured:
                kubectl("scale", "deployment", "gitops-demo", "--replicas=1", "-n", NS)
                mutations += 1
                log(f"  mutation {mutations} - watching for uncorrected drift")
                drift_since = time.time()
                corrected = False
                watch_end = time.time() + 25
                while time.time() < watch_end:
                    if desired_replicas() == "3":
                        corrected = True
                        break
                    if time.time() - drift_since >= 5 and app_sync() == "OutOfSync":
                        uncorrected = time.time() - drift_since
                        log(f"    drift uncorrected for {uncorrected:.1f}s, app OutOfSync"
                            " - refreshing UI and capturing as soon as the panel flips")
                        try:
                            page.locator('text=REFRESH').first.click(timeout=4000)
                        except Exception:
                            pass
                        flipped = False
                        flip_end = time.time() + 8
                        while time.time() < flip_end:
                            if page.locator('text=OutOfSync').count() > 0:
                                flipped = True
                                break
                            page.wait_for_timeout(300)
                        if flipped:
                            out = CAPTURES / "argocd-ui-suppressed-outofsync.png"
                            page.screenshot(path=str(out))
                            log(f"    captured {out.name} (panel confirmed OutOfSync)")
                            mout = CAPTURES / "argocd-ui-suppressed-outofsync-mobile-crop.png"
                            crop_sync_card(out, mout)
                            log(f"    captured {mout.name} (crop of the sync status card)")
                        else:
                            log("    panel never flipped before the window closed - retrying")
                        captured = flipped
                        break
                    time.sleep(0.4)
                if not captured:
                    note = "corrected before confirmation" if corrected else "no stable window"
                    log(f"    {note} - mutating again")
                    continue
            browser.close()
            if not captured:
                raise SystemExit("suppression window never stabilized - capture skipped")
    finally:
        pf.terminate()
    log("done - desired state untouched; the last mutation heals on its own")


if __name__ == "__main__":
    main()
