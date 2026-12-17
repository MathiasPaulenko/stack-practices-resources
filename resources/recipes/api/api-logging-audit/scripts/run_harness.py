from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import httpx

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "out"
FIXTURES = ROOT / "fixtures"

STACKS = {
    "python": {
        "cwd": ROOT / "python",
        "port": 8101,
        "command": [sys.executable, "-m", "uvicorn", "app:app", "--host", "127.0.0.1", "--port", "8101"],
    },
    "node": {
        "cwd": ROOT / "node",
        "port": 8102,
        "command": ["node", "app.js"],
    },
    "java": {
        "cwd": ROOT / "java",
        "port": 8103,
        "command": ["java", "-jar", "target/audit-demo.jar", "--server.port=8103"],
    },
}

SECRET_METADATA = {
    "note": "customer asked twice\nsecond line",
    "password": "correct horse battery staple",
    "session_token": "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJkZW1vIn0.signature",
}

SCENARIOS = [
    {
        "name": "refund_success",
        "method": "POST",
        "path": "/orders/42/refund",
        "correlation_id": "corr-refund-success-001",
        "authorization": "Bearer demo-user-42",
        "json": {"amount_cents": 2550, "reason": "customer requested", "metadata": SECRET_METADATA},
        "expected_status": 200,
    },
    {
        "name": "refund_failure",
        "method": "POST",
        "path": "/orders/42/refund",
        "correlation_id": "corr-refund-failure-001",
        "authorization": "Bearer demo-user-42",
        "json": {"amount_cents": 100500, "reason": "customer requested", "metadata": SECRET_METADATA},
        "expected_status": 422,
    },
    {
        "name": "refund_denied",
        "method": "POST",
        "path": "/orders/42/refund",
        "correlation_id": "corr-refund-denied-001",
        "authorization": None,
        "json": {"amount_cents": 2550, "reason": "customer requested", "metadata": SECRET_METADATA},
        "expected_status": 403,
    },
    {
        "name": "export_success",
        "method": "GET",
        "path": "/orders/42/export",
        "correlation_id": "corr-export-success-001",
        "authorization": "Bearer demo-user-42",
        "json": None,
        "expected_status": 200,
    },
]


def wait_for_health(port: int, process: subprocess.Popen[Any], log_path: Path) -> None:
    deadline = time.monotonic() + 40
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"process on port {port} exited early; see {log_path}")
        try:
            response = httpx.get(f"http://127.0.0.1:{port}/health", timeout=1)
            if response.status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.25)
    raise RuntimeError(f"process on port {port} did not become healthy; see {log_path}")


def send_matrix(port: int) -> dict[str, dict[str, Any]]:
    results: dict[str, dict[str, Any]] = {}
    with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=5) as client:
        for scenario in SCENARIOS:
            headers = {
                "X-Correlation-Id": scenario["correlation_id"],
                "X-Forwarded-For": "198.51.100.23",
                "User-Agent": "audit-harness/1.0",
            }
            if scenario["authorization"]:
                headers["Authorization"] = scenario["authorization"]
            response = client.request(
                scenario["method"],
                scenario["path"],
                headers=headers,
                json=scenario["json"],
            )
            if response.status_code != scenario["expected_status"]:
                raise RuntimeError(
                    f"{scenario['name']} returned {response.status_code}, "
                    f"expected {scenario['expected_status']}: {response.text}"
                )
            results[scenario["name"]] = {
                "status_code": response.status_code,
                "correlation_id": response.headers.get("x-correlation-id", ""),
            }
    return results


def stop_process(process: subprocess.Popen[Any]) -> None:
    process.terminate()
    try:
        process.wait(timeout=8)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=8)


def run_stack(name: str, definition: dict[str, Any]) -> dict[str, dict[str, Any]]:
    out_dir = OUT / name
    shutil.rmtree(out_dir, ignore_errors=True)
    out_dir.mkdir(parents=True, exist_ok=True)
    log_path = OUT / f"{name}.log"

    env = os.environ.copy()
    env["AUDIT_TEST_MODE"] = "true"
    env["AUDIT_OUT_DIR"] = str(out_dir)
    env["PORT"] = str(definition["port"])

    with log_path.open("w", encoding="utf-8") as log:
        process = subprocess.Popen(
            definition["command"],
            cwd=definition["cwd"],
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        try:
            wait_for_health(definition["port"], process, log_path)
            responses = send_matrix(definition["port"])
        finally:
            stop_process(process)

    source = out_dir / "audit.jsonl"
    if not source.exists():
        raise RuntimeError(f"{name} did not write {source}")
    shutil.copyfile(source, FIXTURES / f"audit-events.{name}.jsonl")
    return responses


def ensure_prerequisites() -> None:
    java_jar = ROOT / "java" / "target" / "audit-demo.jar"
    if not java_jar.exists():
        raise RuntimeError("missing java/target/audit-demo.jar; run `mvn package` in java/ first")
    if not (ROOT / "node" / "node_modules" / "express").exists():
        raise RuntimeError("missing node dependencies; run `npm install` in node/ first")


def main() -> int:
    ensure_prerequisites()
    OUT.mkdir(exist_ok=True)
    FIXTURES.mkdir(exist_ok=True)
    responses: dict[str, Any] = {}
    for name, definition in STACKS.items():
        responses[name] = run_stack(name, definition)
    (FIXTURES / "harness-responses.json").write_text(
        json.dumps(responses, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
        newline="\n",
    )

    sys.path.insert(0, str(ROOT / "scripts"))
    import verify_audit_trail

    result = verify_audit_trail.verify_fixtures()
    print((FIXTURES / "verification-report.txt").read_text(encoding="utf-8"))
    if result["failed"] == 0:
        shutil.rmtree(OUT)
    return 0 if result["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
