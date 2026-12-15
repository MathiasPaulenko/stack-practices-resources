"""Verify that the OpenAPI fragment documents the observed contract behavior."""

import json
from pathlib import Path

import yaml

ROOT = Path(__file__).parent
SPEC = ROOT / "openapi_snippet.yaml"
TRANSCRIPT = ROOT / "results" / "wire-contract.json"
OUTPUT = ROOT / "results" / "openapi-alignment.json"

CHECKS = [
    {
        "check": "validation-error-envelope",
        "scenario": "validation_error_envelope",
        "path": "/v1/users",
        "method": "post",
        "status": 422,
        "headers": ["x-request-id"],
    },
    {
        "check": "create-order",
        "scenario": "create_order",
        "path": "/v1/orders",
        "method": "post",
        "status": 201,
        "headers": ["location", "etag", "x-request-id"],
    },
    {
        "check": "idempotent-replay",
        "scenario": "idempotent_replay",
        "path": "/v1/orders",
        "method": "post",
        "status": 201,
        "headers": ["location", "etag", "x-request-id"],
    },
    {
        "check": "canonical-idempotent-replay",
        "scenario": "idempotent_replay_canonical_body",
        "path": "/v1/orders",
        "method": "post",
        "status": 201,
        "headers": ["location", "etag", "x-request-id"],
    },
    {
        "check": "idempotency-mismatch",
        "scenario": "idempotency_mismatch",
        "path": "/v1/orders",
        "method": "post",
        "status": 409,
        "headers": ["x-request-id"],
    },
    {
        "check": "read-order",
        "scenario": "read_order_with_etag",
        "path": "/v1/orders/{id}",
        "method": "get",
        "status": 200,
        "headers": ["etag", "cache-control", "x-request-id"],
    },
    {
        "check": "conditional-read",
        "scenario": "conditional_read_304",
        "path": "/v1/orders/{id}",
        "method": "get",
        "status": 304,
        "headers": ["etag", "cache-control", "x-request-id"],
    },
    {
        "check": "conditional-write-success",
        "scenario": "conditional_write_success",
        "path": "/v1/orders/{id}",
        "method": "patch",
        "status": 200,
        "headers": ["etag", "x-request-id"],
    },
    {
        "check": "conditional-write-stale",
        "scenario": "conditional_write_412",
        "path": "/v1/orders/{id}",
        "method": "patch",
        "status": 412,
        "headers": ["x-request-id"],
    },
    {
        "check": "cursor-page-one",
        "scenario": "cursor_page_one",
        "path": "/v1/users",
        "method": "get",
        "status": 200,
        "headers": ["x-request-id"],
    },
    {
        "check": "rate-limit-accepted",
        "scenario": "rate_limit_first",
        "path": "/v1/rate-limited",
        "method": "get",
        "status": 200,
        "headers": ["x-ratelimit-limit", "x-ratelimit-remaining", "x-ratelimit-reset", "x-request-id"],
    },
    {
        "check": "rate-limit-rejected",
        "scenario": "rate_limit_rejected",
        "path": "/v1/rate-limited",
        "method": "get",
        "status": 429,
        "headers": [
            "retry-after",
            "x-ratelimit-limit",
            "x-ratelimit-remaining",
            "x-ratelimit-reset",
            "x-request-id",
        ],
    },
    {
        "check": "rate-limit-after-reset",
        "scenario": "rate_limit_after_reset",
        "path": "/v1/rate-limited",
        "method": "get",
        "status": 200,
        "headers": ["x-ratelimit-limit", "x-ratelimit-remaining", "x-ratelimit-reset", "x-request-id"],
    },
    {
        "check": "deprecated-endpoint",
        "scenario": "deprecated_endpoint",
        "path": "/v1/legacy-users",
        "method": "get",
        "status": 200,
        "headers": ["deprecation", "sunset", "link", "x-request-id"],
    },
]


def collect_checks(spec_path: Path = SPEC, transcript_path: Path = TRANSCRIPT) -> list[dict]:
    spec = yaml.safe_load(spec_path.read_text(encoding="utf-8"))
    transcript = json.loads(transcript_path.read_text(encoding="utf-8"))
    scenarios = {item["name"]: item for item in transcript["scenarios"]}
    rows = []

    for check in CHECKS:
        problems = []
        scenario = scenarios.get(check["scenario"])
        if scenario is None:
            problems.append(f"scenario missing from transcript: {check['scenario']}")
            observed_status = None
            observed_headers = set()
        else:
            observed_status = scenario["response"]["status"]
            observed_headers = {name.lower() for name in scenario["response"]["headers"]}
            if observed_status != check["status"]:
                problems.append(f"transcript status is {observed_status}, expected {check['status']}")

        operation = spec.get("paths", {}).get(check["path"], {}).get(check["method"])
        if operation is None:
            problems.append(f"operation missing from OpenAPI: {check['method'].upper()} {check['path']}")
            documented_headers = set()
        else:
            response_spec = operation.get("responses", {}).get(str(check["status"]))
            if response_spec is None:
                problems.append(f"response {check['status']} missing from OpenAPI")
                documented_headers = set()
            else:
                documented_headers = {name.lower() for name in response_spec.get("headers", {})}

        for header in check["headers"]:
            if header not in documented_headers:
                problems.append(f"header not documented in OpenAPI: {header}")
            if scenario is not None and header not in observed_headers:
                problems.append(f"header not observed in transcript: {header}")

        rows.append(
            {
                "check": check["check"],
                "scenario": check["scenario"],
                "operation": f"{check['method'].upper()} {check['path']}",
                "status": check["status"],
                "headers": check["headers"],
                "passed": not problems,
                "problems": problems,
            }
        )
    return rows


def main() -> None:
    rows = collect_checks()
    payload = {
        "generated_by": "python verify_openapi_alignment.py",
        "spec": "openapi_snippet.yaml",
        "transcript": "results/wire-contract.json",
        "passed": sum(1 for row in rows if row["passed"]),
        "failed": sum(1 for row in rows if not row["passed"]),
        "checks": rows,
    }
    OUTPUT.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {OUTPUT} with {payload['passed']} passed and {payload['failed']} failed checks")
    if payload["failed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
