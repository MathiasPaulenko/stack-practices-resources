"""Recorded Cloudflare Rulesets API fixture used by tests and generated evidence."""

from __future__ import annotations

import json
import urllib.error
from typing import Any

API_PREFIX = "https://api.cloudflare.test/client/v4"


class FakeResponse:
    def __init__(self, payload: dict[str, Any], status: int = 200):
        self.payload = payload
        self.status = status

    def read(self) -> bytes:
        return json.dumps(self.payload).encode()

    def getcode(self) -> int:
        return self.status

    def close(self) -> None:
        pass


class RecordingCloudflareTransport:
    def __init__(self, entrypoint_status: int = 200, existing_rules: list[dict[str, Any]] | None = None):
        self.entrypoint_status = entrypoint_status
        self.existing_rules = existing_rules if existing_rules is not None else [
            {
                "id": "preexisting-rule",
                "ref": "customer_existing_cache_rule",
                "description": "Customer rule that must survive deployment",
                "expression": "(http.host eq \"example.com\")",
                "action": "set_cache_settings",
                "action_parameters": {"cache": True},
                "enabled": True,
            }
        ]
        self.requests: list[dict[str, Any]] = []

    def __call__(self, request: Any) -> FakeResponse:
        method = request.get_method()
        path = request.full_url.removeprefix(API_PREFIX + "/")
        payload = json.loads(request.data.decode()) if request.data else None
        record = {"method": method, "path": path, "payload": payload}
        self.requests.append(record)

        if method == "GET" and path.endswith("/http_request_cache_settings/entrypoint"):
            if self.entrypoint_status == 404:
                raise urllib.error.HTTPError(
                    request.full_url,
                    404,
                    "Not Found",
                    {},
                    FakeResponse({"success": False, "errors": [{"message": "ruleset not found"}]}, 404),
                )
            return FakeResponse(
                {
                    "success": True,
                    "result": {
                        "id": "cache-entrypoint-ruleset",
                        "kind": "zone",
                        "phase": "http_request_cache_settings",
                        "rules": self.existing_rules,
                    },
                }
            )

        if method == "POST" and path.endswith("/rules"):
            stored = dict(payload)
            position = stored.pop("position", None)
            stored.setdefault("id", f"server-{stored.get('ref', len(self.existing_rules))}")
            insert_at = len(self.existing_rules)
            if position:
                if "before" in position:
                    anchor = position["before"]
                    insert_at = 0 if anchor == "" else next(
                        i for i, rule in enumerate(self.existing_rules) if rule.get("id") == anchor
                    )
                elif "after" in position:
                    anchor = position["after"]
                    insert_at = len(self.existing_rules) if anchor == "" else next(
                        i + 1 for i, rule in enumerate(self.existing_rules) if rule.get("id") == anchor
                    )
                else:
                    insert_at = position["index"] - 1
            self.existing_rules.insert(insert_at, stored)
            return FakeResponse({"success": True, "result": {"id": stored["id"]}})

        if method == "PATCH" and "/rules/" in path:
            rule_id = path.rsplit("/", 1)[-1]
            for index, existing in enumerate(self.existing_rules):
                if existing.get("id") != rule_id:
                    continue
                if set(payload or {}) == {"position"}:
                    moved = self.existing_rules.pop(index)
                    position = payload["position"]
                    if "after" in position:
                        anchor = position["after"]
                        insert_at = len(self.existing_rules) if anchor == "" else next(
                            i + 1 for i, rule in enumerate(self.existing_rules) if rule.get("id") == anchor
                        )
                    elif "before" in position:
                        anchor = position["before"]
                        insert_at = 0 if anchor == "" else next(
                            i for i, rule in enumerate(self.existing_rules) if rule.get("id") == anchor
                        )
                    else:
                        insert_at = position["index"] - 1
                    self.existing_rules.insert(insert_at, moved)
                else:
                    self.existing_rules[index] = dict(payload, id=rule_id)
                return FakeResponse({"success": True, "result": {"id": rule_id}})
            return FakeResponse({"success": False, "errors": [{"message": "rule not found"}]}, 404)

        if method in {"POST", "PATCH"}:
            return FakeResponse({"success": True, "result": {"id": "written"}})
        raise AssertionError(f"unexpected request: {method} {path}")

    @property
    def writes(self) -> list[dict[str, Any]]:
        return [request for request in self.requests if request["method"] in {"POST", "PUT", "PATCH", "DELETE"}]
