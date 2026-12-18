"""Measure event-rate limiting in real browser engines with synthetic event streams."""

import json
import statistics
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUTPUT_PATH = ROOT / "evidence" / "browser-event-lab.json"

SCENARIOS = {
    "input": {
        "events": 15,
        "intervalMs": 40,
        "waitMs": 150,
        "workMs": 1,
    },
    "scroll": {
        "events": 110,
        "intervalMs": 5,
        "waitMs": 150,
        "workMs": 1,
    },
    "resize": {
        "events": 110,
        "intervalMs": 5,
        "waitMs": 150,
        "workMs": 1,
    },
}
STRATEGIES = {
    "input": ["raw", "debounce", "throttle"],
    "scroll": ["raw", "debounce", "throttle", "raf"],
    "resize": ["raw", "debounce", "throttle", "raf", "resizeobserver"],
}
REPETITIONS = 3

PAGE_HTML = """<!doctype html>
<html>
  <body>
    <input id="lab-input" aria-label="query">
    <div id="lab-scroller" style="height: 100px; overflow: auto">
      <div style="height: 1000px"></div>
    </div>
    <div id="lab-resize-target" style="width: 100px; height: 20px"></div>
  </body>
</html>"""


def median(numbers):
    return round(float(statistics.median(numbers)), 3)


def run_one(browser, scenario: str, strategy: str, repetition: int) -> dict:
    context = browser.new_context()
    page = context.new_page()
    page.set_default_timeout(15000)
    page.set_content(PAGE_HTML)
    debounce_source = (ROOT / "src" / "debounce.js").read_text(encoding="utf-8")
    throttle_source = (ROOT / "src" / "throttle.js").read_text(encoding="utf-8")
    page.add_script_tag(content=f"{debounce_source}\nwindow.labDebounce = debounce;")
    page.add_script_tag(content=f"{throttle_source}\nwindow.labThrottle = throttle;")
    page.add_script_tag(content=(ROOT / "test" / "browser-lab-page.js").read_text(encoding="utf-8"))

    config = dict(SCENARIOS[scenario])
    config["scenario"] = scenario
    config["strategy"] = strategy
    result = page.evaluate("(config) => window.runEventLab(config)", config)
    result["repetition"] = repetition
    context.close()
    return result


def summarize(browser_results: list[dict]) -> list[dict]:
    rows = []
    for browser_result in browser_results:
        for scenario, strategies in STRATEGIES.items():
            runs = [run for run in browser_result["runs"] if run["scenario"] == scenario]
            raw_work = median([
                run["totalWorkMs"] for run in runs if run["strategy"] == "raw"
            ])
            raw_count = median([
                run["callbackCount"] for run in runs if run["strategy"] == "raw"
            ])
            for strategy in strategies:
                strategy_runs = [run for run in runs if run["strategy"] == strategy]
                callback_count = median([run["callbackCount"] for run in strategy_runs])
                total_work = median([run["totalWorkMs"] for run in strategy_runs])
                rows.append({
                    "browser": browser_result["browser"],
                    "browserVersion": browser_result["browserVersion"],
                    "scenario": scenario,
                    "strategy": strategy,
                    "callbackCountMedian": callback_count,
                    "callbackReductionPct": round((1 - callback_count / raw_count) * 100, 1),
                    "totalWorkMsMedian": total_work,
                    "workReductionPct": round((1 - total_work / raw_work) * 100, 1),
                })
    return rows


def assert_invariants(summary: list[dict]) -> None:
    for row in summary:
        scenario = row["scenario"]
        expected_events = SCENARIOS[scenario]["events"]
        if row["strategy"] == "raw":
            assert row["callbackCountMedian"] == expected_events, row
        if row["strategy"] == "debounce":
            assert row["callbackCountMedian"] == 1, row
        if row["strategy"] in {"throttle", "raf", "resizeobserver"}:
            assert row["callbackCountMedian"] < expected_events, row


def main() -> None:
    browser_results = []
    with sync_playwright() as playwright:
        for browser_name in ["chromium", "firefox", "webkit"]:
            browser_type = getattr(playwright, browser_name)
            browser = browser_type.launch(headless=True)
            runs = []
            for scenario, strategies in STRATEGIES.items():
                for strategy in strategies:
                    for repetition in range(REPETITIONS):
                        runs.append(run_one(browser, scenario, strategy, repetition))
            browser_results.append({
                "browser": browser_name,
                "browserVersion": browser.version,
                "runs": runs,
            })
            browser.close()

    summary = summarize(browser_results)
    assert_invariants(summary)

    report = {
        "artifact": ["src/debounce.js", "src/throttle.js"],
        "runner": "Playwright Python; headless browsers; fresh context per run; synthetic event streams",
        "repetitionsPerCell": REPETITIONS,
        "scenarios": SCENARIOS,
        "summary": summary,
        "browsers": browser_results,
    }
    OUTPUT_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    for row in summary:
        print(
            f"{row['browser']} {row['scenario']} {row['strategy']}: "
            f"{row['callbackCountMedian']} callbacks, {row['totalWorkMsMedian']} ms work"
        )
    print(f"evidence written to {OUTPUT_PATH.relative_to(Path.cwd())}")


if __name__ == "__main__":
    main()
