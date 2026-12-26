"""Capture real RabbitMQ management UI evidence for the DLQ runbook drill.

Run after `scripts/run_drill.py` with the compose stack up. Requires:
    pip install playwright && playwright install chromium

Captures the post-closeout broker state: source queue depth 2, DLQ depth 1,
and the held message's real x-death headers produced by broker dead-lettering.
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "captures"
BASE = "http://localhost:15672"


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1600, "height": 900}, device_scale_factor=2)
        page.goto(BASE, wait_until="networkidle", timeout=20000)
        page.fill('input[name="username"]', "admin")
        page.fill('input[name="password"]', "admin")
        page.click('input[type="submit"]')
        page.wait_for_url("**/#/", timeout=15000)
        page.wait_for_timeout(1200)

        page.goto(f"{BASE}/#/queues", wait_until="networkidle", timeout=15000)
        page.wait_for_timeout(1200)
        page.locator("#maincontent, #main").first.screenshot(path=str(OUT / "rabbitmq-queues-post-closeout.png"))

        page.goto(f"{BASE}/#/queues/%2F/runbook.orders.dlq", wait_until="networkidle", timeout=15000)
        page.wait_for_timeout(1000)
        page.locator('h2:has-text("Get messages")').first.click()
        page.wait_for_timeout(500)
        page.locator('input[type="submit"][value="Get Message(s)"]').first.click()
        page.wait_for_timeout(1500)

        section = page.locator('.section:has(h2:has-text("Get messages"))').first
        if section.count() == 0:
            section = page.locator('h2:has-text("Get messages")').first.locator("xpath=..")
        section.scroll_into_view_if_needed()
        page.wait_for_timeout(400)
        section.screenshot(path=str(OUT / "rabbitmq-dlq-message-xdeath.png"))
        browser.close()

    # Right-side crops drop empty whitespace so the evidence stays legible when
    # scaled into the page (the truncated payload row loses nothing).
    keep_width_ratio = {
        "rabbitmq-queues-post-closeout": 0.6875,
        "rabbitmq-dlq-message-xdeath": 0.78125,
    }
    for name in ("rabbitmq-queues-post-closeout", "rabbitmq-dlq-message-xdeath"):
        png = OUT / f"{name}.png"
        image = Image.open(png).convert("RGB")
        width, height = image.size
        scale = 1920 / width
        image = image.resize((1920, round(height * scale)), Image.LANCZOS)
        image = image.crop((0, 0, round(1920 * keep_width_ratio[name]), image.height))
        image.save(OUT / f"{name}.webp", "WEBP", quality=82, method=6)
        png.unlink()
    print("captures written to", OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
