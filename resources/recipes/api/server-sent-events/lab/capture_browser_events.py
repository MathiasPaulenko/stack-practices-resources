#!/usr/bin/env python3
"""Measure EventSource behavior in a real Chromium browser."""

import argparse
import json
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from playwright.sync_api import sync_playwright

RECORDER = """
(path) => {
  window.__sseEvents = [];
  window.__sseErrors = [];
  const record = (event) => {
    window.__sseEvents.push({
      type: event.type,
      data: event.data,
      lastEventId: event.lastEventId,
      atMs: performance.now()
    });
  };
  window.__sse = new EventSource(path);
  window.__sse.onmessage = record;
  window.__sse.addEventListener('notice', record);
  window.__sse.addEventListener('reset', record);
  window.__sse.onerror = () => {
    window.__sseErrors.push({ readyState: window.__sse.readyState, atMs: performance.now() });
  };
}
"""


def start_recorder(page, path):
    page.evaluate(RECORDER, path)


def stop_and_read(page):
    return page.evaluate(
        """
        () => {
          if (window.__sse) window.__sse.close();
          return { events: window.__sseEvents || [], errors: window.__sseErrors || [] };
        }
        """
    )


def wait_for_events(page, count, timeout=5000):
    page.wait_for_function(f"(window.__sseEvents || []).length >= {count}", timeout=timeout)


def measure_canonical(page):
    start_recorder(page, "/canonical")
    wait_for_events(page, 3)
    result = stop_and_read(page)
    events = result["events"]
    checks = {
        "three_events": len(events) == 3,
        "simple_message": events[0]["type"] == "message" and events[0]["data"] == "hello" and events[0]["lastEventId"] == "1",
        "named_multiline": events[1]["type"] == "notice" and events[1]["data"] == "first line\nsecond line" and events[1]["lastEventId"] == "2",
        "heartbeat_not_dispatched": len(events) == 3 and events[2]["data"] == "done" and events[2]["lastEventId"] == "3",
    }
    return {"events": events, "errors": result["errors"], "checks": checks}


def measure_reconnect(page, base, replay_requests):
    start_recorder(page, "/replay")
    wait_for_events(page, 4, timeout=6000)
    result = stop_and_read(page)
    events = result["events"]
    errors = result["errors"]
    resume_delta = None
    if len(events) >= 3 and errors:
        resume_delta = round(events[2]["atMs"] - errors[0]["atMs"], 1)
    with urllib.request.urlopen(base + "/debug/replay-requests", timeout=3) as response:
        server_log = json.loads(response.read().decode())
    last_event_id = server_log[-1].get("lastEventId") if server_log else None
    checks = {
        "initial_events": [event["lastEventId"] for event in events[:2]] == ["1", "2"],
        "replayed_events": [event["lastEventId"] for event in events[2:4]] == ["3", "4"],
        "server_received_last_event_id": last_event_id == "2",
        "retry_interval_observed": resume_delta is not None and 150 <= resume_delta <= 1200,
    }
    return {
        "events": events,
        "errors": errors,
        "resume_after_close_ms": resume_delta,
        "server_observed_replay_requests": server_log[-2:],
        "checks": checks,
    }


def measure_edge(page):
    start_recorder(page, "/edge")
    page.wait_for_timeout(1000)
    result = stop_and_read(page)
    events = result["events"]
    checks = {
        "three_complete_events": len(events) == 3,
        "unknown_field_ignored": events[0]["data"] == "kept" if events else False,
        "invalid_retry_ignored": len(events) >= 2 and events[1]["data"] == "retry unchanged",
        "nul_id_ignored": len(events) >= 3 and events[2]["lastEventId"] == "7",
        "incomplete_final_event_discarded": all("trailing incomplete" not in event["data"] for event in events),
    }
    return {"events": events, "errors": result["errors"], "checks": checks}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:18081")
    parser.add_argument("--out", default="results/browser-events.json")
    args = parser.parse_args()

    base = args.base.rstrip("/")
    replay_requests = []

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page()

        def capture_request(request):
            if "/replay" in request.url:
                replay_requests.append({"url": request.url, "headers": request.headers})

        page.on("request", capture_request)
        page.goto(base + "/healthz")
        browser_version = browser.version

        canonical = measure_canonical(page)
        reconnect = measure_reconnect(page, base, replay_requests)
        edge = measure_edge(page)
        browser.close()

    checks = {
        "canonical": all(canonical["checks"].values()),
        "reconnect": all(reconnect["checks"].values()),
        "edge": all(edge["checks"].values()),
    }
    dataset = {
        "label": "sse-browser-eventsource-contract",
        "browser": f"Chromium {browser_version} (Playwright)",
        "backend": base,
        "measured_on": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "runner": "lab/capture_browser_events.py",
        "canonical": canonical,
        "reconnect": reconnect,
        "edge": edge,
        "checks": checks,
    }

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(dataset, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(checks, indent=2))
    print("wrote", out)

    if not all(checks.values()):
        sys.exit(1)


if __name__ == "__main__":
    main()
