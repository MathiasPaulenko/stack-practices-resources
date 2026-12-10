#!/usr/bin/env python3
"""Capture the browser connection-limit experiment deterministically.

Drives a real Chromium against the lab's /labtest/connlimit.html page and,
in a single run, captures everything the article cites:

  - sse-browser-connlimit-stalled.png — mid-test, streams 1-6 streaming,
    7-8 stalled (before the programmatic close frees the slots)
  - sse-browser-connlimit-after.png — post-release state
  - browser-connlimit.json — window.__log extracted when the page signals done

Timing is precise because polling happens inside one persistent script,
not across automation roundtrips. Requires: pip install playwright &&
python -m playwright install chromium, and the lab up with the server
published on the host (compose does this at 127.0.0.1:18080).

Usage: python capture-browser-connlimit.py [--url URL] [--out DIR]
"""

import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from playwright.sync_api import sync_playwright


def wait_until_t(page, target_ms, timeout_s=60):
    """Poll in-page time until performance.now() reaches target_ms."""
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        t = page.evaluate("performance.now()")
        if t >= target_ms:
            return t
        time.sleep(0.15)
    raise TimeoutError(f"page never reached t={target_ms}ms")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:18080/labtest/connlimit.html")
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent.parent / "results"))
    ap.add_argument("--close-at", type=int, default=20000, help="must match the page default")
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    # shoot the stalled state late enough that tick counts look meaningful
    # but with margin before the close; the after shot once 7-8 stream
    stalled_at = args.close_at - 5500
    after_at = args.close_at + 2500

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 700, "height": 420})
        page.goto(args.url)

        wait_until_t(page, stalled_at)
        page.screenshot(path=str(out / "sse-browser-connlimit-stalled.png"))
        t_shot = page.evaluate("performance.now()")
        print(f"stalled screenshot at t={t_shot:.0f}ms")

        wait_until_t(page, after_at)
        page.screenshot(path=str(out / "sse-browser-connlimit-after.png"))
        print(f"after screenshot at t={page.evaluate('performance.now()'):.0f}ms")

        page.wait_for_function("document.title === 'done'", timeout=30000)
        log = page.evaluate("window.__log")
        browser.close()

    streams = sorted(log, key=lambda r: r["stream"])
    first_early = streams[0]["firstTickMs"]
    close_ms = streams[0]["closedAtMs"]
    first_late = streams[6]["firstTickMs"]
    delta = first_late - close_ms if close_ms and first_late else None

    dataset = {
        "label": "browser-connection-limit",
        "browser": "Chromium (Playwright), plain HTTP/1.1, same origin",
        "experiment": "8 EventSource streams to /events opened at once; streams 1-2 close programmatically",
        "measured_on": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "streams": streams,
        "reading": (
            f"streams 1-6 connect immediately (first tick ~{first_early}ms); streams 7-8 receive "
            f"nothing until {first_late}ms — {delta}ms after streams 1-2 closed at {close_ms}ms "
            "and freed their connection slots"
        ),
    }
    (out / "browser-connlimit.json").write_text(json.dumps(dataset, indent=2) + "\n", encoding="utf-8")
    print("wrote", out / "browser-connlimit.json")
    print(json.dumps({k: dataset[k] for k in ("streams",)}, indent=2))
    print(f"derived: first tick 1-6 = {first_early}ms ({first_early/1000:.1f}s), close at {close_ms}ms, "
          f"first tick 7-8 = {first_late}ms ({first_late/1000:.1f}s), release delta = {delta}ms")


if __name__ == "__main__":
    main()
