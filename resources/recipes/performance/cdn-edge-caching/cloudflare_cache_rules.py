#!/usr/bin/env python3
"""Apply cache rules to Cloudflare without replacing unrelated rules."""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable

API_ROOT = "https://api.cloudflare.com/client/v4"
ROOT = Path(__file__).parent
RULE_KEYS = ("ref", "description", "expression", "action", "action_parameters", "enabled")

Transport = Callable[[urllib.request.Request], Any]


def canonical_rule(rule: dict[str, Any]) -> dict[str, Any]:
    return {key: rule.get(key) for key in RULE_KEYS}


class CloudflareClient:
    def __init__(self, token: str, base_url: str = API_ROOT, transport: Transport | None = None):
        self.token = token
        self.base_url = base_url.rstrip("/")
        self.transport = transport or self._urlopen

    @staticmethod
    def _urlopen(request: urllib.request.Request) -> Any:
        return urllib.request.urlopen(request, timeout=30)

    def request(self, method: str, path: str, payload: dict[str, Any] | None = None) -> tuple[int, dict[str, Any]]:
        url = f"{self.base_url}/{path.lstrip('/')}"
        body = json.dumps(payload).encode() if payload is not None else None
        request = urllib.request.Request(url, data=body, method=method)
        request.add_header("Authorization", f"Bearer {self.token}")
        request.add_header("Content-Type", "application/json")
        try:
            response = self.transport(request)
            data = json.loads(response.read().decode())
            return response.getcode(), data
        except urllib.error.HTTPError as error:
            raw = error.read().decode()
            try:
                data = json.loads(raw) if raw else {}
            except json.JSONDecodeError:
                data = {"errors": [{"message": raw}]}
            return error.code, data


def load_rules(path: Path) -> list[dict[str, Any]]:
    rules = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(rules, list) or not rules:
        raise ValueError("rules file must contain a non-empty JSON array")
    for rule in rules:
        if rule.get("action") != "set_cache_settings" or not rule.get("ref"):
            raise ValueError("each rule needs a ref and action=set_cache_settings")
    return rules


def api_error(status: int, body: dict[str, Any], action: str) -> RuntimeError:
    messages = [str(item.get("message", item)) for item in body.get("errors", [])]
    detail = "; ".join(messages) or json.dumps(body, sort_keys=True)
    return RuntimeError(f"{action} failed with HTTP {status}: {detail}")


def ensure_rules(
    client: CloudflareClient,
    zone_id: str,
    rules: list[dict[str, Any]],
    apply: bool = False,
) -> dict[str, Any]:
    operations: list[dict[str, Any]] = []
    entrypoint_path = f"zones/{zone_id}/rulesets/phases/http_request_cache_settings/entrypoint"
    status, body = client.request("GET", entrypoint_path)

    if status == 404:
        payload = {
            "name": "StackPractices cache settings",
            "kind": "zone",
            "phase": "http_request_cache_settings",
            "rules": rules,
        }
        operations.append({"decision": "create_ruleset", "method": "POST", "path": f"zones/{zone_id}/rulesets", "refs": [rule["ref"] for rule in rules]})
        if apply:
            write_status, write_body = client.request("POST", f"zones/{zone_id}/rulesets", payload)
            if write_status >= 300 or not write_body.get("success", False):
                raise api_error(write_status, write_body, "create ruleset")
    elif 200 <= status < 300:
        result = body.get("result") or {}
        ruleset_id = result.get("id")
        if not ruleset_id:
            raise RuntimeError("entrypoint response did not include a ruleset id")
        existing_by_ref = {rule.get("ref"): rule for rule in result.get("rules", []) if rule.get("ref")}
        for rule_index, desired in enumerate(rules):
            existing = existing_by_ref.get(desired["ref"])
            path = f"zones/{zone_id}/rulesets/{ruleset_id}/rules"
            if existing is None:
                payload = desired
                for later_rule in rules[rule_index + 1:]:
                    later_existing = existing_by_ref.get(later_rule["ref"])
                    if later_existing is not None:
                        payload = dict(desired, position={"before": later_existing["id"]})
                        break
                operations.append({"decision": "create_rule", "method": "POST", "path": path, "ref": desired["ref"]})
                if apply:
                    write_status, write_body = client.request("POST", path, payload)
                    if write_status >= 300 or not write_body.get("success", False):
                        raise api_error(write_status, write_body, f"create rule {desired['ref']}")
            elif canonical_rule(existing) != canonical_rule(desired):
                rule_path = f"{path}/{existing['id']}"
                operations.append({"decision": "update_rule", "method": "PATCH", "path": rule_path, "ref": desired["ref"]})
                if apply:
                    write_status, write_body = client.request("PATCH", rule_path, desired)
                    if write_status >= 300 or not write_body.get("success", False):
                        raise api_error(write_status, write_body, f"update rule {desired['ref']}")
            else:
                operations.append({"decision": "unchanged", "method": None, "path": None, "ref": desired["ref"]})

        ordered_refs = [rule.get("ref") for rule in result.get("rules", []) if rule.get("ref")]
        for index in range(len(rules) - 1):
            before_ref = rules[index]["ref"]
            after_ref = rules[index + 1]["ref"]
            if before_ref not in ordered_refs or after_ref not in ordered_refs:
                continue
            if ordered_refs.index(before_ref) < ordered_refs.index(after_ref):
                continue

            moving_rule = existing_by_ref[after_ref]
            anchor_rule = existing_by_ref[before_ref]
            rule_path = f"zones/{zone_id}/rulesets/{ruleset_id}/rules/{moving_rule['id']}"
            payload = {"position": {"after": anchor_rule["id"]}}
            operations.append({"decision": "reorder_rule", "method": "PATCH", "path": rule_path, "ref": after_ref})
            if apply:
                write_status, write_body = client.request("PATCH", rule_path, payload)
                if write_status >= 300 or not write_body.get("success", False):
                    raise api_error(write_status, write_body, f"reorder rule {after_ref}")
            ordered_refs.remove(after_ref)
            ordered_refs.insert(ordered_refs.index(before_ref) + 1, after_ref)
    else:
        raise api_error(status, body, "read cache-rules entrypoint")

    return {
        "mode": "apply" if apply else "dry-run",
        "zone_id": zone_id,
        "operations": operations,
        "note": "dry-run reads the entrypoint but performs no writes; rerun with --apply after reviewing the plan",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zone-id", default=os.environ.get("CLOUDFLARE_ZONE_ID"))
    parser.add_argument("--token", default=os.environ.get("CLOUDFLARE_API_TOKEN"))
    parser.add_argument("--rules-file", type=Path, default=ROOT / "cloudflare-rules.json")
    parser.add_argument("--base-url", default=os.environ.get("CLOUDFLARE_API_BASE_URL", API_ROOT))
    parser.add_argument("--apply", action="store_true", help="write changes; without this flag the script only prints a plan")
    args = parser.parse_args(argv)

    rules = load_rules(args.rules_file)
    if not args.zone_id or not args.token:
        parser.error("provide --zone-id/--token or set CLOUDFLARE_ZONE_ID/CLOUDFLARE_API_TOKEN")

    client = CloudflareClient(args.token, args.base_url)
    result = ensure_rules(client, args.zone_id, rules, apply=args.apply)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
