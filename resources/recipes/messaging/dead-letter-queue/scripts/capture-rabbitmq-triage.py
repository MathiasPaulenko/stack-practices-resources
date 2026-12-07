"""Capture the RabbitMQ management UI triage evidence for the DLQ recipe.

Self-contained: starts the rabbitmq service from docker-compose.yml, poisons a
message into lab.orders.dlq without consuming it, and uses headless Chromium
(Playwright) to crop two pieces of evidence from the management console:

1. results/rabbitmq-triage-dlq-message.webp — the dead-lettered message detail
   with the x-death array expanded (reason, count, original queue) and payload.
2. results/rabbitmq-triage-queue-depth.webp — the queues overview showing the
   DLQ depth after the poison message lands.

Requirements: docker compose, pika, playwright + chromium, Pillow.

    python -m pip install pika playwright Pillow
    python -m playwright install chromium

Run it from the companion directory:

    python scripts/capture-rabbitmq-triage.py [--keep-up]
"""
import argparse
import base64
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pika
from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
MAIN_QUEUE = "lab.orders"
DLX = "lab.orders.dlx"
DLQ = "lab.orders.dlq"
PAYLOAD = (ROOT / "fixtures" / "poison-order.json").read_bytes()
MANAGEMENT = "http://localhost:15672"


def run(cmd: list[str]) -> str:
    return subprocess.run(cmd, check=True, capture_output=True, text=True, cwd=ROOT).stdout.strip()


def wait_healthy() -> None:
    for _ in range(40):
        status = subprocess.run(
            ["docker", "inspect", "-f", "{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}", "dead-letter-queue-rabbitmq-1"],
            capture_output=True, text=True,
        ).stdout.strip()
        if status == "healthy":
            return
        time.sleep(2)
    raise RuntimeError("rabbitmq container did not become healthy")


def dlq_depth() -> int:
    req = urllib.request.Request(f"{MANAGEMENT}/api/queues/%2F/{DLQ}")
    req.add_header("Authorization", "Basic " + base64.b64encode(b"guest:guest").decode())
    with urllib.request.urlopen(req, timeout=5) as response:
        return json.loads(response.read()).get("messages", 0)


def poison_into_dlq() -> int:
    policy = json.dumps({
        "dead-letter-exchange": DLX,
        "dead-letter-routing-key": DLQ,
        "delivery-limit": 3,
    })
    run([
        "docker", "compose", "exec", "-T", "rabbitmq",
        "rabbitmqctl", "set_policy", "lab-dlx", "^lab\\.orders$", policy,
        "--apply-to", "queues",
    ])
    connection = pika.BlockingConnection(pika.ConnectionParameters("localhost", heartbeat=30))
    channel = connection.channel()
    channel.exchange_declare(exchange=DLX, exchange_type="direct", durable=True)
    channel.queue_declare(queue=DLQ, durable=True, arguments={"x-queue-type": "quorum"})
    channel.queue_bind(queue=DLQ, exchange=DLX, routing_key=DLQ)
    channel.queue_declare(queue=MAIN_QUEUE, durable=True, arguments={"x-queue-type": "quorum"})
    channel.queue_purge(MAIN_QUEUE)
    channel.queue_purge(DLQ)
    channel.basic_publish(
        exchange="",
        routing_key=MAIN_QUEUE,
        body=PAYLOAD,
        properties=pika.BasicProperties(
            delivery_mode=2,
            content_type="application/json",
            message_id="lab-poison-rabbitmq-001",
        ),
    )

    rejections = 0
    deadline = time.time() + 20
    while time.time() < deadline:
        method, _props, _body = channel.basic_get(queue=MAIN_QUEUE, auto_ack=False)
        if method is not None:
            rejections += 1
            channel.basic_reject(delivery_tag=method.delivery_tag, requeue=True)
        try:
            if dlq_depth() >= 1:
                connection.close()
                return rejections
        except Exception:
            pass
        time.sleep(0.3)
    connection.close()
    raise RuntimeError("poison message did not reach the DLQ")


def login(page) -> None:
    page.goto(MANAGEMENT + "/")
    page.fill("#username", "guest")
    page.fill("#password", "guest")
    page.click("input[type=submit]")
    page.wait_for_url("**/#/", timeout=10000)


def capture_message_detail(page, target_png: Path) -> None:
    page.goto(f"{MANAGEMENT}/#/queues/%2F/{DLQ}")
    page.wait_for_timeout(1200)
    page.click("h2:text-is('Get messages')")
    page.wait_for_timeout(400)
    page.select_option("form[action='#/queues/get'] select[name=ackmode]", "ack_requeue_true")
    page.click("form[action='#/queues/get'] input[type=submit]")
    page.wait_for_selector("pre.msg-payload", timeout=10000)
    # the message detail renders progressively: the x-death nested table is
    # inserted before the payload pre, so wait for it before measuring geometry
    page.wait_for_selector("text=delivery_limit", timeout=10000)
    page.wait_for_timeout(900)

    box = page.evaluate("""() => {
      const start = [...document.querySelectorAll('h3')].find(h => h.textContent.trim() === 'Message 1');
      if (!start) return null;
      start.scrollIntoView({block: 'start'});
      window.scrollBy(0, -90);
      return true;
    }""")
    if box is None:
        raise RuntimeError("message detail heading not found")
    page.wait_for_timeout(300)
    # clip is viewport-relative: measure after scrolling, without scroll offsets
    box = page.evaluate("""() => {
      const start = [...document.querySelectorAll('h3')].find(h => h.textContent.trim() === 'Message 1');
      const end = document.querySelector('pre.msg-payload');
      if (!start || !end) return null;
      const a = start.getBoundingClientRect();
      const b = end.getBoundingClientRect();
      const pad = 10;
      return {
        x: Math.max(0, a.left - pad),
        y: Math.max(0, a.top - pad),
        width: Math.min(document.documentElement.clientWidth, Math.max(a.right, b.right) + pad) - Math.max(0, a.left - pad),
        height: (b.bottom + pad) - (a.top - pad),
      };
    }""")
    if box is None:
        raise RuntimeError("message detail elements not found")
    page.screenshot(path=str(target_png), clip=box)


def capture_queue_depth(page, target_png: Path) -> None:
    page.goto(f"{MANAGEMENT}/#/queues")
    page.wait_for_selector("table.list", timeout=10000)
    page.wait_for_timeout(1200)
    table = page.query_selector("table.list")
    table.screenshot(path=str(target_png))


def to_webp(png_path: Path, webp_path: Path, quality: int = 82) -> int:
    with Image.open(png_path) as image:
        image.save(webp_path, "WEBP", quality=quality, method=6)
    size = webp_path.stat().st_size
    png_path.unlink()
    return size


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--keep-up", action="store_true", help="leave the rabbitmq container running")
    args = parser.parse_args()

    run(["docker", "compose", "up", "-d", "rabbitmq"])
    wait_healthy()
    rejections = poison_into_dlq()
    print(f"poison message dead-lettered after {rejections} scripted rejections; depth confirmed via management API")

    tmp_message = RESULTS / "_triage-message.png"
    tmp_queues = RESULTS / "_triage-queues.png"
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page(viewport={"width": 1400, "height": 1100}, device_scale_factor=2)
            login(page)
            capture_message_detail(page, tmp_message)
            capture_queue_depth(page, tmp_queues)
            browser.close()
    except Exception:
        for tmp in (tmp_message, tmp_queues):
            tmp.unlink(missing_ok=True)
        if not args.keep_up:
            subprocess.run(["docker", "compose", "down", "-v"], capture_output=True, cwd=ROOT)
        raise

    size_message = to_webp(tmp_message, RESULTS / "rabbitmq-triage-dlq-message.webp")
    size_queues = to_webp(tmp_queues, RESULTS / "rabbitmq-triage-queue-depth.webp")
    print(f"results/rabbitmq-triage-dlq-message.webp ({size_message // 1024} KB)")
    print(f"results/rabbitmq-triage-queue-depth.webp ({size_queues // 1024} KB)")

    if not args.keep_up:
        subprocess.run(["docker", "compose", "down", "-v"], capture_output=True, cwd=ROOT)
        print("compose project removed")
    else:
        print("rabbitmq left running at http://localhost:15672 (guest/guest)")


if __name__ == "__main__":
    sys.exit(main())
