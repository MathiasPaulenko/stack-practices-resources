from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cloudflare_cache_rules import CloudflareClient, canonical_rule, ensure_rules, load_rules
from mock_cloudflare import API_PREFIX, RecordingCloudflareTransport

ROOT = Path(__file__).resolve().parents[1]
ZONE = "zone-fixture"


def run_fixture(apply: bool, existing_rules=None):
    transport = RecordingCloudflareTransport(existing_rules=existing_rules)
    client = CloudflareClient("token", API_PREFIX, transport)
    rules = load_rules(ROOT / "cloudflare-rules.json")
    result = ensure_rules(client, ZONE, rules, apply=apply)
    return result, transport, rules


def test_apply_adds_only_missing_rules_and_never_replaces_ruleset():
    result, transport, rules = run_fixture(apply=True)

    assert [operation["decision"] for operation in result["operations"]] == ["create_rule", "create_rule"]
    methods = [request["method"] for request in transport.requests]
    assert "PUT" not in methods
    assert "DELETE" not in methods
    assert methods == ["GET", "POST", "POST"]

    write_paths = [request["path"] for request in transport.writes]
    assert write_paths == [
        f"zones/{ZONE}/rulesets/cache-entrypoint-ruleset/rules",
        f"zones/{ZONE}/rulesets/cache-entrypoint-ruleset/rules",
    ]
    written_refs = [request["payload"]["ref"] for request in transport.writes]
    assert written_refs == [rule["ref"] for rule in rules]
    assert "customer_existing_cache_rule" not in written_refs
    assert all(request["payload"].get("rules") is None for request in transport.writes)
    final_refs = [rule.get("ref") for rule in transport.existing_rules]
    assert final_refs == ["customer_existing_cache_rule"] + [rule["ref"] for rule in rules]


def test_dry_run_plans_writes_without_performing_them():
    result, transport, rules = run_fixture(apply=False)

    assert result["mode"] == "dry-run"
    assert [operation["decision"] for operation in result["operations"]] == ["create_rule", "create_rule"]
    assert transport.writes == []
    assert len(transport.requests) == 1


def test_identical_rules_are_idempotent():
    desired = load_rules(ROOT / "cloudflare-rules.json")
    existing = [dict(rule, id=f"server-{index}") for index, rule in enumerate(desired)]
    result, transport, _ = run_fixture(apply=True, existing_rules=existing)

    assert [operation["decision"] for operation in result["operations"]] == ["unchanged", "unchanged"]
    assert transport.writes == []


def test_changed_rule_is_patched_by_id_not_recreated():
    desired = load_rules(ROOT / "cloudflare-rules.json")
    changed = dict(desired[0], id="server-static")
    changed["action_parameters"] = dict(changed["action_parameters"], edge_ttl={"mode": "override_origin", "default": 60})
    existing = [changed, dict(desired[1], id="server-bypass")]
    result, transport, _ = run_fixture(apply=True, existing_rules=existing)

    assert result["operations"][0]["decision"] == "update_rule"
    assert result["operations"][1]["decision"] == "unchanged"
    assert len(transport.writes) == 1
    write = transport.writes[0]
    assert write["method"] == "PATCH"
    assert write["path"].endswith("/rules/server-static")
    assert write["payload"] == desired[0]
    assert canonical_rule(transport.existing_rules[0]) == canonical_rule(desired[0])


def test_missing_entrypoint_creates_one_ruleset_in_rule_order():
    transport = RecordingCloudflareTransport(entrypoint_status=404, existing_rules=[])
    client = CloudflareClient("token", API_PREFIX, transport)
    rules = load_rules(ROOT / "cloudflare-rules.json")
    result = ensure_rules(client, ZONE, rules, apply=True)

    assert result["operations"][0]["decision"] == "create_ruleset"
    assert len(transport.writes) == 1
    payload = transport.writes[0]["payload"]
    assert payload["phase"] == "http_request_cache_settings"
    assert [rule["ref"] for rule in payload["rules"]] == [rule["ref"] for rule in rules]


def test_missing_earlier_rule_is_inserted_before_existing_bypass():
    desired = load_rules(ROOT / "cloudflare-rules.json")
    existing = [dict(desired[1], id="server-bypass")]
    result, transport, _ = run_fixture(apply=True, existing_rules=existing)

    assert [operation["decision"] for operation in result["operations"]] == ["create_rule", "unchanged"]
    write = transport.writes[0]
    assert write["method"] == "POST"
    assert write["payload"]["ref"] == desired[0]["ref"]
    assert write["payload"]["position"] == {"before": "server-bypass"}
    assert [rule.get("ref") for rule in transport.existing_rules] == [desired[0]["ref"], desired[1]["ref"]]


def test_reversed_matching_rules_are_reordered_so_bypass_stays_last():
    desired = load_rules(ROOT / "cloudflare-rules.json")
    existing = [dict(desired[1], id="server-bypass"), dict(desired[0], id="server-static")]
    result, transport, _ = run_fixture(apply=True, existing_rules=existing)

    assert any(operation["decision"] == "reorder_rule" for operation in result["operations"])
    write = transport.writes[-1]
    assert write["method"] == "PATCH"
    assert write["path"].endswith("/rules/server-bypass")
    assert write["payload"] == {"position": {"after": "server-static"}}
    assert [rule.get("ref") for rule in transport.existing_rules] == [desired[0]["ref"], desired[1]["ref"]]


def test_canonical_rule_ignores_server_generated_id():
    desired = load_rules(ROOT / "cloudflare-rules.json")[0]
    assert canonical_rule(dict(desired, id="server-id", last_updated="2027-01-02")) == canonical_rule(desired)


def test_reorder_evidence_files_match_the_recorded_repair():
    data = json.loads((ROOT / "outputs" / "cloudflare-reorder-fixture.json").read_text(encoding="utf-8"))
    transcript = (ROOT / "outputs" / "cloudflare-reorder-transcript.txt").read_text(encoding="utf-8")

    assert data["before_rule_refs"] == ["stackp_bypass_private_v1", "stackp_static_assets_v1"]
    assert data["after_rule_refs"] == ["stackp_static_assets_v1", "stackp_bypass_private_v1"]
    assert data["order_restored"] is True
    assert data["correction_write"] == {
        "method": "PATCH",
        "path": "zones/zone-fixture/rulesets/cache-entrypoint-ruleset/rules/server-bypass",
        "payload": {"position": {"after": "server-static"}},
    }
    assert [request["method"] for request in data["request_sequence"]] == ["GET", "PATCH"]
    assert data["whole_ruleset_put_used"] is False
    assert data["delete_used"] is False
    assert transcript == (
        "scenario: existing zone has bypass before static\n"
        "before: stackp_bypass_private_v1 -> stackp_static_assets_v1\n"
        "operation: reorder_rule\n"
        "write: PATCH zones/zone-fixture/rulesets/cache-entrypoint-ruleset/rules/server-bypass\n"
        "payload: {\"position\":{\"after\":\"server-static\"}}\n"
        "after: stackp_static_assets_v1 -> stackp_bypass_private_v1\n"
        "whole-ruleset PUT: no\n"
        "DELETE: no\n"
    )
