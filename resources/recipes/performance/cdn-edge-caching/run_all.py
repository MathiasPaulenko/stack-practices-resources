"""Regenerate the companion evidence and run every local verification."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from cloudflare_cache_rules import CloudflareClient, ensure_rules, load_rules
from mock_cloudflare import API_PREFIX, RecordingCloudflareTransport

ROOT = Path(__file__).parent
OUTPUT_DIR = ROOT / "outputs"
PYTHON = sys.executable


def write_cloudflare_fixture() -> dict:
    transport = RecordingCloudflareTransport()
    client = CloudflareClient("token", API_PREFIX, transport)
    rules = load_rules(ROOT / "cloudflare-rules.json")
    result = ensure_rules(client, "zone-fixture", rules, apply=True)
    before_refs = ["customer_existing_cache_rule"]
    after_refs = [rule.get("ref") for rule in transport.existing_rules]
    payload = {
        "scenario": "existing cache-rules entrypoint contains one unrelated customer rule",
        "before_rule_refs": before_refs,
        "after_rule_refs": after_refs,
        "preexisting_rule_preserved": "customer_existing_cache_rule" in after_refs,
        "operations": result["operations"],
        "request_sequence": [{"method": request["method"], "path": request["path"]} for request in transport.requests],
        "whole_ruleset_put_used": any(request["method"] == "PUT" for request in transport.requests),
        "preexisting_rule_resubmitted": any(request["payload"] and request["payload"].get("ref") == "customer_existing_cache_rule" for request in transport.writes),
        "rule_refs_in_order": [rule["ref"] for rule in rules],
    }
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUTPUT_DIR / "cloudflare-fixture-diff.json").write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return payload


def write_cloudflare_reorder_fixture() -> dict:
    desired = load_rules(ROOT / "cloudflare-rules.json")
    existing = [
        dict(desired[1], id="server-bypass"),
        dict(desired[0], id="server-static"),
    ]
    before_refs = [rule["ref"] for rule in existing]
    transport = RecordingCloudflareTransport(existing_rules=existing)
    client = CloudflareClient("token", API_PREFIX, transport)
    result = ensure_rules(client, "zone-fixture", desired, apply=True)
    after_refs = [rule.get("ref") for rule in transport.existing_rules]
    reorder_operation = next(operation for operation in result["operations"] if operation["decision"] == "reorder_rule")
    correction_write = transport.writes[-1]
    payload = {
        "scenario": "existing cache-rules entrypoint has the bypass rule before the static-assets rule",
        "before_rule_refs": before_refs,
        "after_rule_refs": after_refs,
        "order_restored": after_refs == [rule["ref"] for rule in desired],
        "operations": result["operations"],
        "correction_write": {
            "method": correction_write["method"],
            "path": correction_write["path"],
            "payload": correction_write["payload"],
        },
        "request_sequence": [{"method": request["method"], "path": request["path"]} for request in transport.requests],
        "whole_ruleset_put_used": any(request["method"] == "PUT" for request in transport.requests),
        "delete_used": any(request["method"] == "DELETE" for request in transport.requests),
    }
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    reorder_json = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    (OUTPUT_DIR / "cloudflare-reorder-fixture.json").write_text(reorder_json, encoding="utf-8")
    transcript = "\n".join(
        [
            "scenario: existing zone has bypass before static",
            "before: " + " -> ".join(before_refs),
            "operation: " + reorder_operation["decision"],
            "write: " + correction_write["method"] + " " + correction_write["path"],
            "payload: " + json.dumps(correction_write["payload"], separators=(",", ":"), sort_keys=True),
            "after: " + " -> ".join(after_refs),
            "whole-ruleset PUT: no" if not payload["whole_ruleset_put_used"] else "whole-ruleset PUT: yes",
            "DELETE: no" if not payload["delete_used"] else "DELETE: yes",
        ]
    )
    (OUTPUT_DIR / "cloudflare-reorder-transcript.txt").write_text(transcript + "\n", encoding="utf-8")
    return payload


def run_step(name: str, command: list[str], log_parts: list[str]) -> None:
    result = subprocess.run(command, cwd=ROOT, text=True, capture_output=True, check=False)
    rendered_command = " ".join(command).replace(PYTHON, "python")
    output = (result.stdout + result.stderr).strip()
    log_parts.append(f"## {name}\n$ {rendered_command}\n{output}")
    if result.returncode != 0:
        raise RuntimeError(f"{name} failed with exit {result.returncode}; see outputs/run-log.txt partial output")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-docker", action="store_true", help="skip Terraform/Fastly validation that requires Docker")
    args = parser.parse_args()

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    log_parts: list[str] = ["CDN edge caching companion run log"]

    run_step("cache-key simulation", [PYTHON, "cache_key_lab.py"], log_parts)
    run_step("local edge probe", [PYTHON, "edge_simulator.py"], log_parts)
    fixture = write_cloudflare_fixture()
    reorder_fixture = write_cloudflare_reorder_fixture()
    fixture_json = json.dumps(fixture, indent=2, sort_keys=True)
    reorder_json = json.dumps(reorder_fixture, indent=2, sort_keys=True)
    log_parts.append("## Cloudflare no-clobber fixture\n$ python run_all.py internal fixture writer\n" + fixture_json)
    log_parts.append("## Cloudflare reorder fixture\n$ python run_all.py internal reorder fixture writer\n" + reorder_json)
    run_step("chart generation", [PYTHON, "make_charts.py"], log_parts)
    run_step("unit and integration tests", [PYTHON, "-m", "pytest", "tests", "-q"], log_parts)
    if args.no_docker:
        log_parts.append("## provider artifact validation\nskipped by --no-docker")
    else:
        run_step("Terraform and Fastly validation", [PYTHON, "validate_provider_artifacts.py"], log_parts)

    log_parts.append("all steps passed")
    (OUTPUT_DIR / "run-log.txt").write_text("\n\n".join(log_parts) + "\n", encoding="utf-8")
    print("all steps passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
