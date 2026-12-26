from __future__ import annotations

import csv
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / ".lab"
EVIDENCE = ROOT / "evidence"
HOST_API = "http://localhost:4010"
CONTAINER_API = "http://api:4010"
DURATION_SECONDS = 20
CENTRAL_START_SECOND = 2
CENTRAL_END_SECOND = 18


def run(command: list[str], *, check: bool = True) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        command,
        cwd=ROOT,
        text=True,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
    )
    if check and result.returncode != 0:
        raise RuntimeError(
            f"command failed ({result.returncode}): {' '.join(command)}\n"
            f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
        )
    return result


def compose(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return run(["docker", "compose", *args], check=check)


def write_text(relative: str, content: str) -> None:
    path = EVIDENCE / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content.replace("\r\n", "\n"), encoding="utf-8", newline="\n")


def write_json(relative: str, data: object) -> None:
    write_text(relative, json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def read_json(path: Path) -> object:
    return json.loads(path.read_text(encoding="utf-8"))


def request(method: str, path: str, payload: dict | None = None, headers: dict | None = None) -> tuple[int, dict]:
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        HOST_API + path,
        data=body,
        method=method,
        headers={"content-type": "application/json", **(headers or {})},
    )
    try:
        with urllib.request.urlopen(req, timeout=5) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        raw = error.read().decode("utf-8")
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            parsed = {"raw": raw}
        return error.code, parsed


def wait_for_api() -> None:
    deadline = datetime.now() + timedelta(seconds=30)
    while datetime.now() < deadline:
        try:
            status, body = request("GET", "/health")
            if status == 200 and body.get("ok") is True:
                return
        except Exception:
            pass
    raise RuntimeError("practice API did not become healthy")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def metric(summary: dict, name: str) -> dict:
    require(name in summary["metrics"], f"summary is missing metric {name}")
    return summary["metrics"][name]


def metric_count(summary: dict, name: str) -> int:
    if name not in summary["metrics"]:
        if name == "dropped_iterations":
            return 0
        raise RuntimeError(f"summary is missing metric {name}")
    data = summary["metrics"][name]
    if "count" in data:
        return int(data["count"])
    raise RuntimeError(f"metric {name} has no count")


def terminal_evidence(command: list[str], result: subprocess.CompletedProcess[str]) -> str:
    return (
        "$ " + " ".join(command) + "\n"
        f"exit code: {result.returncode}\n\n"
        + result.stdout
        + ("\nstderr:\n" + result.stderr if result.stderr else "")
    )


def reset_api() -> None:
    status, body = request("POST", "/__reset", {})
    require(status == 200 and body.get("ok") is True, "API reset failed")


def direct_write_safety_probe() -> dict:
    reset_api()

    def login(email: str) -> str:
        status, body = request(
            "POST",
            "/login",
            {"email": email, "password": "load-test-password"},
        )
        require(status == 200, f"direct probe login failed for {email}")
        return body["accessToken"]

    key = "direct-probe-cart-write-1"
    headers_one = {
        "authorization": f"Bearer {login('load.user01@example.test')}",
        "idempotency-key": key,
    }
    headers_two = {
        "authorization": f"Bearer {login('load.user02@example.test')}",
        "idempotency-key": key,
    }
    first_status, first = request("POST", "/cart/items", {"productId": 1, "quantity": 1}, headers_one)
    cross_status, cross = request("POST", "/cart/items", {"productId": 1, "quantity": 1}, headers_two)
    second_status, second = request("POST", "/cart/items", {"productId": 1, "quantity": 1}, headers_one)
    state_status, state = request("GET", "/__state")
    require(state_status == 200, "could not read state after direct probe")
    writes_created = len(state["writes"])
    proof = {
        "firstStatus": first_status,
        "crossUserStatus": cross_status,
        "crossUserError": cross.get("error"),
        "secondStatus": second_status,
        "sameWriteId": first.get("writeId") == second.get("writeId"),
        "deduplicated": second.get("deduplicated") is True,
        "writesCreated": writes_created,
    }
    require(first_status == 201, "first direct write should be 201")
    require(cross_status == 409, "cross-user idempotency replay should be 409")
    require(proof["crossUserError"] == "idempotency_key_owned_by_another_user", "cross-user replay returned the wrong error")
    require(second_status == 200, "replayed direct write should be 200")
    require(proof["sameWriteId"], "replayed write returned a different writeId")
    require(proof["deduplicated"], "replayed write was not marked deduplicated")
    require(writes_created == 1, "replayed idempotency key created more than one write")
    write_json("write-safety-direct-probe.json", proof)
    reset_api()
    return proof


def k6_command(script: str, summary_path: str | None = None, json_path: str | None = None, extra_env: dict | None = None) -> list[str]:
    command = ["docker", "compose", "run", "--rm", "-e", f"BASE_URL={CONTAINER_API}"]
    for key, value in (extra_env or {}).items():
        command.extend(["-e", f"{key}={value}"])
    command.extend(["k6", "run"])
    if summary_path:
        command.extend(["--summary-export", summary_path])
    if json_path:
        command.extend(["--out", f"json={json_path}"])
    command.append(script)
    return command


def parse_points(path: Path) -> list[tuple[datetime, str]]:
    points: list[tuple[datetime, str]] = []
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            if row.get("type") != "Point" or row.get("metric") != "http_req_duration":
                continue
            endpoint = row["data"].get("tags", {}).get("endpoint")
            if not endpoint:
                continue
            completed_at = datetime.fromisoformat(row["data"]["time"].replace("Z", "+00:00"))
            started_at = completed_at - timedelta(milliseconds=row["data"]["value"])
            points.append((started_at, endpoint))
    require(points, "no endpoint-tagged http_req_duration points found")
    return sorted(points)


def write_start_spacing_csv(points: list[tuple[datetime, str]], mix: dict, first_point: datetime) -> None:
    rows = []
    for name, target in mix["targets"].items():
        starts = sorted(timestamp for timestamp, endpoint in points if endpoint == name)
        target_gap_ms = 1000 / target["ratePerSecond"]
        for gap_index, (earlier, later) in enumerate(zip(starts, starts[1:]), start=1):
            gap_ms = (later - earlier).total_seconds() * 1000
            rows.append(
                {
                    "endpoint": name,
                    "gap_index": gap_index,
                    "previous_start_offset_ms": round((earlier - first_point).total_seconds() * 1000, 3),
                    "start_offset_ms": round((later - first_point).total_seconds() * 1000, 3),
                    "gap_ms": round(gap_ms, 3),
                    "target_gap_ms": round(target_gap_ms, 3),
                    "deviation_percent": round((gap_ms / target_gap_ms - 1) * 100, 4),
                }
            )

    expected_rows = len(points) - len(mix["targets"])
    require(len(rows) == expected_rows, f"spacing export has {len(rows)} rows, expected {expected_rows}")
    with (EVIDENCE / "start-spacing.csv").open("w", encoding="utf-8", newline="") as handle:
        fieldnames = [
            "endpoint",
            "gap_index",
            "previous_start_offset_ms",
            "start_offset_ms",
            "gap_ms",
            "target_gap_ms",
            "deviation_percent",
        ]
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def analyze_suite(summary_path: Path, points_path: Path) -> dict:
    summary = read_json(summary_path)
    mix = read_json(ROOT / "traffic-mix.json")
    points = parse_points(points_path)
    first_point = points[0][0]

    per_second_rows = []
    endpoint_names = list(mix["targets"].keys())
    for second in range(DURATION_SECONDS + 1):
        start = first_point + timedelta(seconds=second)
        end = start + timedelta(seconds=1)
        counts = Counter(endpoint for timestamp, endpoint in points if start <= timestamp < end)
        row = {"second": second, "total": sum(counts.values())}
        row.update({name: counts.get(name, 0) for name in endpoint_names})
        per_second_rows.append(row)

    total_target_rate = sum(target["ratePerSecond"] for target in mix["targets"].values())
    total_share = sum(target["share"] for target in mix["targets"].values())
    require(abs(total_share - 1) < 0.000001, f"traffic mix shares sum to {total_share}, not 1")
    for name, target in mix["targets"].items():
        expected_share = target["ratePerSecond"] / total_target_rate
        require(
            abs(target["share"] - expected_share) < 0.000001,
            f"{name} share {target['share']} does not match rate share {expected_share}",
        )

    endpoints = []
    for name, target in mix["targets"].items():
        starts = sorted(timestamp for timestamp, endpoint in points if endpoint == name)
        gaps_ms = [
            (later - earlier).total_seconds() * 1000
            for earlier, later in zip(starts, starts[1:])
        ]
        require(gaps_ms, f"{name} has too few timed requests to measure spacing")
        gaps_ms.sort()
        middle = len(gaps_ms) // 2
        median_gap_ms = (
            gaps_ms[middle]
            if len(gaps_ms) % 2 == 1
            else (gaps_ms[middle - 1] + gaps_ms[middle]) / 2
        )
        observed_rate = 1000 / median_gap_ms
        rate_error_percent = abs(observed_rate - target["ratePerSecond"]) / target["ratePerSecond"] * 100
        summary_count = metric_count(summary, f"applied_{name}")
        duration_metric = metric(summary, f"http_req_duration{{endpoint:{name}}}")
        expected_threshold = f"p(95)<{target['sloP95Ms']}"
        require(
            expected_threshold in duration_metric.get("thresholds", {}),
            f"{name} is missing suite threshold {expected_threshold}",
        )
        contract_metric = metric(summary, f"contract_failures_{name}")
        require(
            "count==0" in contract_metric.get("thresholds", {}),
            f"{name} is missing contract failure threshold count==0",
        )
        endpoints.append(
            {
                "endpoint": name,
                "targetRatePerSecond": target["ratePerSecond"],
                "targetShare": target["share"],
                "requestStarts": len(starts),
                "summaryCount": summary_count,
                "medianInterarrivalMs": median_gap_ms,
                "observedRatePerSecond": observed_rate,
                "rateErrorPercent": rate_error_percent,
                "p95Ms": duration_metric["p(95)"],
                "sloP95Ms": target["sloP95Ms"],
            }
        )
        require(rate_error_percent <= 1, f"{name} rate error {rate_error_percent:.3f}% exceeds 1%")
        require(duration_metric["p(95)"] < target["sloP95Ms"], f"{name} p95 crossed its SLO")
        require(metric_count(summary, f"contract_failures_{name}") == 0, f"{name} had contract failures")

    checks_metric = metric(summary, "checks")
    require(checks_metric["fails"] == 0, "suite had failed checks")
    require("rate===1" in checks_metric.get("thresholds", {}), "suite is missing checks threshold rate===1")
    dropped_metric = metric(summary, "dropped_iterations")
    require(metric_count(summary, "dropped_iterations") == 0, "suite dropped iterations")
    require("count==0" in dropped_metric.get("thresholds", {}), "suite is missing dropped_iterations threshold count==0")
    failed = metric(summary, "http_req_failed")
    failed_rate = failed.get("rate", failed.get("value"))
    require(failed_rate == 0, "suite had failed HTTP requests")
    require("rate===0" in failed.get("thresholds", {}), "suite is missing http_req_failed threshold rate===0")

    measured_at = date.today().isoformat()

    data = {
        "methodology": {
            "measuredAt": measured_at,
            "durationSeconds": DURATION_SECONDS,
            "rateMeasurement": "inverse of the median gap between reconstructed request-start times for each endpoint; k6 JSON points are timestamped at request completion, so start time is point time minus http_req_duration",
            "boundaryCaveat": "raw iteration totals can include one extra iteration on the final duration boundary; spacing is the stable rate measurement",
            "targetTotalRatePerSecond": sum(target["ratePerSecond"] for target in mix["targets"].values()),
        },
        "endpoints": endpoints,
        "droppedIterations": metric_count(summary, "dropped_iterations"),
        "summary": {
            "iterations": metric_count(summary, "iterations"),
            "httpReqs": metric_count(summary, "http_reqs"),
            "checksPassed": metric(summary, "checks")["passes"],
            "checksFailed": metric(summary, "checks")["fails"],
        },
    }

    write_json("applied-mix.json", data)
    write_start_spacing_csv(points, mix, first_point)
    with (EVIDENCE / "applied-rps.csv").open("w", encoding="utf-8", newline="") as handle:
        fieldnames = ["second", *endpoint_names, "total"]
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(per_second_rows)
    return data


def write_write_distribution_csv(state: dict) -> None:
    attempts = state.get("writeAttempts", [])
    users = sorted({attempt["user"] for attempt in attempts})
    rows = []
    for user in users:
        user_attempts = [attempt for attempt in attempts if attempt["user"] == user]
        counts = Counter(attempt["type"] for attempt in user_attempts)
        rows.append(
            {
                "user": user,
                "cart_write": counts.get("cart_write", 0),
                "checkout_write": counts.get("checkout_write", 0),
                "total": len(user_attempts),
            }
        )

    require(rows, "write distribution has no users")
    require(sum(row["total"] for row in rows) == len(attempts), "write distribution does not match write attempts")
    require(sum(row["cart_write"] for row in rows) == state["writeCounts"]["cart_write"], "cart write distribution mismatch")
    require(sum(row["checkout_write"] for row in rows) == state["writeCounts"]["checkout_write"], "checkout write distribution mismatch")
    with (EVIDENCE / "write-distribution.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["user", "cart_write", "checkout_write", "total"], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def analyze_write_state(direct_probe: dict) -> dict:
    status, state = request("GET", "/__state")
    require(status == 200, "could not read post-run server state")
    attempts = state.get("writeAttempts", [])
    require(attempts, "post-run state has no write attempts")
    write_write_distribution_csv(state)
    keys = [(attempt["type"], attempt["idempotencyKey"]) for attempt in attempts]
    key_counts = Counter(keys)
    duplicate_keys = sum(count - 1 for count in key_counts.values())
    outcome_counts = Counter(attempt["outcome"] for attempt in attempts)
    owner_by_key = {}
    cross_user_conflicts = 0
    for attempt in attempts:
        key = (attempt["type"], attempt["idempotencyKey"])
        if key in owner_by_key and owner_by_key[key] != attempt["user"]:
            cross_user_conflicts += 1
        owner_by_key[key] = attempt["user"]

    proof = {
        "directIdempotencyProbe": direct_probe,
        "loadRun": {
            "writeCounts": state["writeCounts"],
            "totalWrites": len(state["writes"]),
            "writeAttempts": len(attempts),
            "createdWrites": outcome_counts.get("created", 0),
            "replayedWriteAttempts": outcome_counts.get("deduplicated", 0),
            "crossUserConflictAttempts": outcome_counts.get("cross_user_conflict", 0),
            "uniqueTypeAndKeyPairs": len(key_counts),
            "duplicateKeys": duplicate_keys,
            "crossUserKeyConflicts": cross_user_conflicts,
            "distinctUsers": len({write["user"] for write in state["writes"]}),
        },
    }
    require(duplicate_keys == 0, "suite reused an idempotency key")
    require(proof["loadRun"]["replayedWriteAttempts"] == 0, "suite replayed an idempotency key")
    require(proof["loadRun"]["crossUserConflictAttempts"] == 0, "suite triggered a cross-user idempotency conflict")
    require(cross_user_conflicts == 0, "one idempotency key was used by multiple users")
    require(len(attempts) == len(state["writes"]), "write attempts and created writes diverged")
    require(proof["loadRun"]["distinctUsers"] >= 6, "write traffic did not use a realistic user pool")
    write_json("write-safety-proof.json", proof)
    write_json("server-state-after-suite.json", state)
    return proof


def run_smoke_gate() -> subprocess.CompletedProcess[str]:
    command = k6_command("smoke.js", extra_env={"RUN_ID": "verification-smoke"})
    result = run(command, check=False)
    write_text("smoke-terminal.txt", terminal_evidence(command, result))
    require(result.returncode == 0, f"smoke gate exited {result.returncode}")
    return result


def run_generator_probe() -> dict:
    outputs = []
    results = {}
    for label, max_vus in [("constrained", 1), ("corrected", 4)]:
        summary_rel = f".lab/generator-{label}-summary.json"
        command = k6_command(
            "generator-probe.js",
            summary_path=f"/work/{summary_rel}",
            extra_env={"MAX_VUS": str(max_vus)},
        )
        result = run(command, check=False)
        outputs.append(terminal_evidence(command, result))
        require(result.returncode == 0, f"generator probe {label} exited {result.returncode}")
        summary = read_json(ROOT / summary_rel)
        results[label] = {
            "maxVUs": max_vus,
            "appliedIterations": metric_count(summary, "applied_product_list"),
            "droppedIterations": metric_count(summary, "dropped_iterations"),
        }

    require(results["constrained"]["droppedIterations"] > 0, "constrained generator did not drop iterations")
    require(results["corrected"]["droppedIterations"] == 0, "corrected generator still dropped iterations")
    require(results["corrected"]["appliedIterations"] >= 240, "corrected generator applied too little load")
    data = {
        "targetRatePerSecond": 50,
        "durationSeconds": 5,
        **results,
    }
    write_json("generator-probe.json", data)
    write_text("generator-probe-terminal.txt", "\n\n---\n\n".join(outputs))
    return data


def run_threshold_probe() -> dict:
    reset_api()
    status, control = request("POST", "/__control/degrade-checkout", {"enabled": True})
    require(status == 200 and control.get("degradeCheckout") is True, "could not degrade checkout")
    summary_rel = ".lab/threshold-probe-summary.json"
    command = k6_command("threshold-probe.js", summary_path=f"/work/{summary_rel}", extra_env={"RUN_ID": "verification-threshold"})
    try:
        result = run(command, check=False)
    finally:
        restore_status, restore = request("POST", "/__control/degrade-checkout", {"enabled": False})
        require(restore_status == 200 and restore.get("degradeCheckout") is False, "could not restore checkout latency")

    write_text("threshold-probe-terminal.txt", terminal_evidence(command, result))
    require(result.returncode == 99, f"threshold probe should exit 99, got {result.returncode}")
    summary = read_json(ROOT / summary_rel)
    checkout = metric(summary, "http_req_duration{endpoint:checkout_write}")
    data = {
        "exitCode": result.returncode,
        "thresholdP95Ms": 450,
        "observedP95Ms": checkout["p(95)"],
        "iterations": metric_count(summary, "applied_checkout_write"),
        "degradedServerDelayMs": 650,
    }
    require(data["observedP95Ms"] > 450, "degraded checkout did not cross the p95 threshold")
    write_json("threshold-probe.json", data)
    shutil.copyfile(ROOT / summary_rel, EVIDENCE / "threshold-probe-summary.json")
    return data


def validate_copyable_workflow() -> None:
    workflow = (ROOT / "load-test-ci.yml").read_text(encoding="utf-8")
    required = [
        "docker compose up -d --build --wait api",
        "k6 run smoke.js",
        "--summary-export /work/reports/suite-summary.json suite.js",
        "- name: Upload k6 evidence\n        if: always()",
        "actions/upload-artifact@v4",
        "if-no-files-found: error",
        "docker compose down --remove-orphans",
    ]
    for needle in required:
        require(needle in workflow, f"load-test-ci.yml is missing {needle}")


def sha256_file(relative: str) -> str:
    return hashlib.sha256((ROOT / relative).read_bytes()).hexdigest()


def image_digest(image: str) -> str:
    output = run(["docker", "image", "inspect", image, "--format", "{{json .RepoDigests}}"]).stdout.strip()
    digests = json.loads(output)
    require(digests, f"no repo digest found for {image}")
    return digests[0]


def write_manifest(k6_version_output: str, results: dict) -> None:
    docker_version = run(["docker", "version", "--format", "{{.Server.Version}}"], check=True).stdout.strip()
    measured_at = date.today().isoformat()
    first_line = next(
        (line for line in k6_version_output.splitlines() if line.strip().startswith("k6 v")),
        k6_version_output.strip().splitlines()[0],
    )
    manifest = {
        "methodology": {
            "measuredAt": measured_at,
            "hostPlatform": platform.platform(),
            "dockerServerVersion": docker_version,
            "k6Version": first_line,
            "k6Image": "grafana/k6:2.4.0@sha256:d41bb79cd8de5a7ad619b53570e3712633e8bff0937010a5c6c57a4747e7a276",
            "k6ImageDigest": image_digest("grafana/k6:2.4.0@sha256:d41bb79cd8de5a7ad619b53570e3712633e8bff0937010a5c6c57a4747e7a276"),
            "apiBaseImage": "node:22-alpine@sha256:83d923b3c7447fd998cbada9d918d67f64efc7375a104f4ce681f0e8cd496400",
            "apiBaseImageDigest": image_digest("node:22-alpine@sha256:83d923b3c7447fd998cbada9d918d67f64efc7375a104f4ce681f0e8cd496400"),
            "artifactSha256": {
                "api/Dockerfile": sha256_file("api/Dockerfile"),
                "docker-compose.yml": sha256_file("docker-compose.yml"),
                "api/server.js": sha256_file("api/server.js"),
                "suite.js": sha256_file("suite.js"),
                "traffic-mix.json": sha256_file("traffic-mix.json"),
                "users.csv": sha256_file("users.csv"),
                "lib/auth.js": sha256_file("lib/auth.js"),
                "lib/endpoints.js": sha256_file("lib/endpoints.js"),
                "lib/metrics.js": sha256_file("lib/metrics.js"),
                "smoke.js": sha256_file("smoke.js"),
                "generator-probe.js": sha256_file("generator-probe.js"),
                "threshold-probe.js": sha256_file("threshold-probe.js"),
                "load-test-ci.yml": sha256_file("load-test-ci.yml"),
                "scripts/verify_lab.py": sha256_file("scripts/verify_lab.py"),
            },
            "commands": [
                "python scripts/verify_lab.py",
            ],
            "commandEvidence": [
                "evidence/smoke-terminal.txt",
                "evidence/suite-terminal.txt",
                "evidence/generator-probe-terminal.txt",
                "evidence/threshold-probe-terminal.txt",
            ],
            "caveats": [
                "The deterministic API validates workload application, thresholds, write isolation, and CI behavior; it does not estimate production capacity.",
                "HTTP timings are machine-dependent. Counts, exit codes, drop behavior, and state assertions are the stable evidence.",
            ],
        },
        "validated": results,
    }
    write_json("verification-manifest.json", manifest)


def main() -> int:
    LAB.mkdir(exist_ok=True)
    EVIDENCE.mkdir(exist_ok=True)
    validate_copyable_workflow()

    compose("build", "api")
    compose("up", "-d", "api")
    wait_for_api()

    try:
        version_result = compose("run", "--rm", "k6", "version")
        write_text("k6-version.txt", version_result.stdout)

        reset_api()
        smoke_result = run_smoke_gate()
        direct_probe = direct_write_safety_probe()

        reset_api()
        summary_rel = "evidence/suite-summary.json"
        points_rel = ".lab/suite-points.jsonl"
        for path in [EVIDENCE / "suite-summary.json", ROOT / points_rel]:
            if path.exists():
                path.unlink()
        command = k6_command(
            "suite.js",
            summary_path=f"/work/{summary_rel}",
            json_path=f"/work/{points_rel}",
            extra_env={"RUN_ID": "verification-suite"},
        )
        suite_result = run(command, check=False)
        write_text("suite-terminal.txt", terminal_evidence(command, suite_result))
        write_proof = analyze_write_state(direct_probe)
        require(suite_result.returncode == 0, f"production-shaped suite exited {suite_result.returncode}")

        mix_data = analyze_suite(EVIDENCE / "suite-summary.json", ROOT / points_rel)
        generator_data = run_generator_probe()
        threshold_data = run_threshold_probe()

        write_manifest(
            version_result.stdout,
            {
                "smoke": {
                    "exitCode": smoke_result.returncode,
                },
                "suite": {
                    "exitCode": suite_result.returncode,
                    "droppedIterations": mix_data["droppedIterations"],
                    "endpointRates": [
                        {
                            "endpoint": endpoint["endpoint"],
                            "observedRatePerSecond": endpoint["observedRatePerSecond"],
                            "targetRatePerSecond": endpoint["targetRatePerSecond"],
                        }
                        for endpoint in mix_data["endpoints"]
                    ],
                },
                "writeSafety": write_proof["loadRun"],
                "generatorProbe": generator_data,
                "thresholdProbe": threshold_data,
            },
        )
        run([sys.executable, "scripts/render_evidence.py"])
    finally:
        if os.environ.get("KEEP_API_UP") != "1":
            compose("down", "--remove-orphans", check=False)

    print("load-testing-k6 lab verified")
    return 0


if __name__ == "__main__":
    sys.exit(main())
