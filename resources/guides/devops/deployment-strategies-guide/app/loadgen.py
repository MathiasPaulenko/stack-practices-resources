import os
import sys
import time
import urllib.error
import urllib.request

TARGET = os.environ.get("TARGET_URL", "http://demo.lab-canary.svc/")
DURATION = float(os.environ.get("DURATION_SECONDS", "35"))
RPS = float(os.environ.get("RPS", "30"))
TIMEOUT = float(os.environ.get("TIMEOUT_SECONDS", "1.0"))

start_wall = time.time()
start_mono = time.monotonic()
end_mono = start_mono + DURATION
interval = 1.0 / RPS
next_at = start_mono + 0.2

print(
    f"# loadgen start_wall={start_wall:.6f} target={TARGET} duration={DURATION} rps={RPS}",
    flush=True,
)

while time.monotonic() < end_mono:
    request_started = time.time()
    mono_started = time.monotonic()
    status = 0
    version = ""
    try:
        with urllib.request.urlopen(TARGET, timeout=TIMEOUT) as response:
            status = response.status
            version = response.headers.get("X-Demo-Version", "")
            response.read()
    except urllib.error.HTTPError as exc:
        status = exc.code
        version = exc.headers.get("X-Demo-Version", "")
        try:
            exc.read()
        except Exception:
            pass
    except Exception:
        status = 0

    latency_ms = (time.monotonic() - mono_started) * 1000.0
    print(f"{time.time():.6f},{status},{version},{latency_ms:.2f}", flush=True)

    next_at += interval
    delay = next_at - time.monotonic()
    if delay > 0:
        time.sleep(delay)
    else:
        next_at = time.monotonic()

print(f"# loadgen end_wall={time.time():.6f}", flush=True)
sys.exit(0)
