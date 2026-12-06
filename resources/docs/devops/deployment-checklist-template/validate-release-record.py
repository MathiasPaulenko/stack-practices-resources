#!/usr/bin/env python3
"""Validate the minimum evidence required in a deployment release record."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError:  # pragma: no cover - depends on the caller's environment
    print("ERROR: install PyYAML first: python -m pip install pyyaml")
    sys.exit(2)

REQUIRED_FIELDS = {
    "artifact_digest": ("evidence", "artifact_digest"),
    "commit_sha": ("evidence", "commit_sha"),
    "pipeline_url": ("evidence", "pipeline_url"),
    "backup_snapshot_id": ("backup", "snapshot_id"),
    "restore_tested_at": ("backup", "restore_tested_at"),
    "baseline_error_rate_pct": ("baseline", "error_rate_pct"),
    "baseline_p95_ms": ("baseline", "p95_ms"),
    "baseline_business_metric": ("baseline", "business_metric_value"),
    "rollback_target": ("rollback", "target"),
    "rollback_trigger": ("rollback", "trigger"),
    "rollback_time_box_minutes": ("rollback", "time_box_minutes"),
    "rollback_owner": ("owners", "rollback_owner"),
    "deployer": ("owners", "deployer"),
    "approver": ("owners", "approver"),
    "on_call": ("owners", "on_call"),
    "observation_window_minutes": ("post_deploy", "observation_window_minutes"),
    "deployer_signoff": ("post_deploy", "deployer_signoff"),
    "on_call_signoff": ("post_deploy", "on_call_signoff"),
}

MIGRATION_FIELDS = {
    "migration_id": ("migration", "id"),
    "migration_reversible": ("migration", "reversible"),
    "migration_duration_minutes": ("migration", "duration_minutes"),
}

NUMERIC_FIELDS = {
    "baseline_error_rate_pct",
    "baseline_p95_ms",
    "rollback_time_box_minutes",
    "observation_window_minutes",
    "migration_duration_minutes",
}

POSITIVE_NUMERIC_FIELDS = {
    "baseline_p95_ms",
    "rollback_time_box_minutes",
    "observation_window_minutes",
    "migration_duration_minutes",
}

PLACEHOLDER_RE = re.compile(r"<[^<>\r\n]+>")


def is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def contains_placeholder(value: Any) -> bool:
    return isinstance(value, str) and bool(PLACEHOLDER_RE.search(value))


def nested_get(data: dict[str, Any], path: tuple[str, str]) -> Any:
    section, key = path
    value = data.get(section, {})
    if not isinstance(value, dict):
        return None
    return value.get(key)


def validate(data: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    fields = dict(REQUIRED_FIELDS)

    migration = data.get("migration", {})
    if isinstance(migration, dict) and migration.get("applies") is True:
        fields.update(MIGRATION_FIELDS)

    for label, path in fields.items():
        value = nested_get(data, path)
        if value in (None, "", [], {}):
            errors.append(f"missing {label}")
        elif label in NUMERIC_FIELDS and not is_number(value):
            errors.append(f"invalid_type {label}: expected number")
        elif label in POSITIVE_NUMERIC_FIELDS and value <= 0:
            errors.append(f"invalid_value {label}: expected positive number")
        elif contains_placeholder(value):
            errors.append(f"placeholder {label}: replace template placeholder with release evidence")

    links = nested_get(data, ("post_deploy", "evidence_links"))
    if not isinstance(links, list) or len(links) < 2:
        errors.append("missing post_deploy.evidence_links: provide at least 2 links")
    elif any(not isinstance(link, str) or contains_placeholder(link) for link in links):
        errors.append("placeholder post_deploy.evidence_links: replace template placeholders with release evidence")

    trigger = nested_get(data, ("rollback", "trigger"))
    if isinstance(trigger, str) and not any(char.isdigit() for char in trigger):
        errors.append("invalid rollback_trigger: include a numeric threshold or time-box")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate a deployment release record.")
    parser.add_argument("record", type=Path, help="Path to release-record YAML")
    args = parser.parse_args()

    try:
        data = yaml.safe_load(args.record.read_text(encoding="utf-8"))
    except OSError as exc:
        print(f"ERROR: cannot read {args.record}: {exc}")
        return 2
    except yaml.YAMLError as exc:
        print(f"ERROR: invalid YAML in {args.record}: {exc}")
        return 2

    if not isinstance(data, dict):
        print("ERROR: release record must be a YAML mapping")
        return 2

    errors = validate(data)
    if errors:
        print(f"FAIL {args.record}")
        for error in errors:
            print(f"- {error}")
        return 1

    print(f"PASS {args.record}")
    print("required evidence present: 18/18")
    if isinstance(data.get("migration"), dict) and data["migration"].get("applies") is True:
        print("migration evidence present: 3/3")
    return 0


if __name__ == "__main__":
    sys.exit(main())
