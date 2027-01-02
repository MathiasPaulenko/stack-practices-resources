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
    log_parts.append("## Cloudflare no-clobber fixture\n$ python run_all.py internal fixture writer\n" + json.dumps(fixture, indent=2, sort_keys=True))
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
