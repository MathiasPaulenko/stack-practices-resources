#!/usr/bin/env python3
"""Scan a normalized inventory for resources left behind by a retired service."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ACTIVE_STATES = {
    "active",
    "available",
    "enabled",
    "issued",
    "in-use",
    "inuse",
    "present",
    "running",
}
RETIRED_STATES = {"deleted", "expired", "revoked", "suspended", "terminated"}


def contains_service(value: Any, service: str) -> bool:
    needle = service.lower()
    if isinstance(value, str):
        return needle in value.lower()
    if isinstance(value, dict):
        return any(contains_service(item, service) for item in value.values())
    if isinstance(value, list):
        return any(contains_service(item, service) for item in value)
    return False


def normalized_state(resource: dict[str, Any]) -> str:
    return str(resource.get("state", "present")).strip().lower()


def dns_references_service(record: dict[str, Any], service: str) -> bool:
    return service.lower() in str(record.get("name", "")).lower()


def resource_references_service(resource: dict[str, Any], service: str) -> bool:
    haystack = {
        "id": resource.get("id", ""),
        "service": resource.get("service", ""),
        "tags": resource.get("tags", {}),
    }
    return contains_service(haystack, service)


def inventory_mentions_service(inventory: dict[str, Any], service: str) -> bool:
    dns_matches = any(dns_references_service(record, service) for record in inventory.get("dns", []))
    resource_matches = any(
        resource_references_service(resource, service) for resource in inventory.get("resources", [])
    )
    return dns_matches or resource_matches


def scan_dns(records: list[dict[str, Any]], service: str) -> tuple[list[str], list[str], list[str]]:
    critical: list[str] = []
    review: list[str] = []
    clean: list[str] = []

    for record in records:
        name = str(record.get("name", ""))
        if not dns_references_service(record, service):
            continue
        status = str(record.get("status", "")).strip().upper()
        answers = [str(answer) for answer in record.get("answers", []) if str(answer).strip()]
        label = f"dns {name}"

        if answers:
            critical.append(f"{label} still resolves to {', '.join(answers)}")
        elif status == "NXDOMAIN":
            clean.append(f"{label} returns no answer (NXDOMAIN)")
        elif status in {"NOERROR", "NODATA"}:
            detail = status or "empty answer"
            review.append(
                f"{label} has an empty answer ({detail}); "
                "check other record types before treating DNS as absent"
            )
        else:
            shown_status = status or "missing status"
            review.append(f"{label} is inconclusive ({shown_status}); rerun the resolver check")

    return critical, review, clean


def scan_resources(resources: list[dict[str, Any]], service: str) -> tuple[list[str], list[str], list[str], list[str]]:
    critical: list[str] = []
    review: list[str] = []
    retained: list[str] = []
    clean: list[str] = []

    for resource in resources:
        if not resource_references_service(resource, service):
            continue

        resource_type = str(resource.get("type", "resource"))
        resource_id = str(resource.get("id", "<sin-id>"))
        detail = str(resource.get("detail", "")).strip()
        label = f"{resource_type} {resource_id}"
        if detail:
            label = f"{label} — {detail}"

        state = normalized_state(resource)
        disposition = str(resource.get("disposition", "retire")).strip().lower()

        if disposition == "retain":
            retained.append(f"{label} (state: {state})")
        elif state in RETIRED_STATES:
            clean.append(f"{label} (state: {state})")
        elif state in ACTIVE_STATES:
            if resource_type in {"iac_reference", "ci_reference", "documentation_reference"}:
                review.append(f"{label}; it can recreate or repoint traffic (state: {state})")
            else:
                critical.append(f"{label} (state: {state})")
        else:
            review.append(f"{label} has unknown state '{state}'")

    return critical, review, retained, clean


def scan_inventory(inventory: dict[str, Any], service: str) -> dict[str, list[str]]:
    dns_critical, dns_review, dns_clean = scan_dns(inventory.get("dns", []), service)
    res_critical, res_review, retained, res_clean = scan_resources(inventory.get("resources", []), service)
    review = dns_review + res_review
    if not inventory_mentions_service(inventory, service):
        review.append(
            f"service {service} appears nowhere in this inventory — check for typos or wrong export"
        )
    return {
        "critical": dns_critical + res_critical,
        "review": review,
        "retained": retained,
        "clean": dns_clean + res_clean,
    }


def print_section(title: str, items: list[str]) -> None:
    if not items:
        return
    print(f"\n{title} ({len(items)})")
    for item in items:
        print(f"- {item}")


def render_report(service: str, inventory_path: Path, findings: dict[str, list[str]]) -> str:
    lines = [
        "Decommissioning residual scan",
        f"Service: {service}",
        f"Inventory: {inventory_path.as_posix()}",
    ]
    sections = [
        ("CRITICAL — active residuals", findings["critical"]),
        ("REVIEW — references or inconclusive checks", findings["review"]),
        ("EXPECTED — explicitly retained", findings["retained"]),
        ("CLEAN — verified absent or retired", findings["clean"]),
    ]
    for title, items in sections:
        if items:
            lines.append(f"\n{title} ({len(items)})")
            lines.extend(f"- {item}" for item in items)

    critical_count = len(findings["critical"])
    review_count = len(findings["review"])
    if critical_count:
        result = f"Result: FAIL — {critical_count} active residual(s), {review_count} item(s) to review"
    elif review_count:
        result = f"Result: REVIEW — no active residuals, {review_count} item(s) still need a decision"
    else:
        result = "Result: PASS — no active residuals in this inventory"
    lines.append(f"\n{result}")
    return "\n".join(lines)


def exit_code(findings: dict[str, list[str]]) -> int:
    if findings["critical"]:
        return 1
    if findings["review"]:
        return 2
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--service", required=True, help="service name or stable tag value")
    parser.add_argument("--inventory", required=True, type=Path, help="normalized inventory JSON")
    args = parser.parse_args(argv)

    try:
        inventory = json.loads(args.inventory.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error: cannot read inventory JSON: {exc}", file=sys.stderr)
        return 64

    if "service" in inventory:
        inventory_service = str(inventory.get("service", ""))
        if inventory_service != args.service:
            print(
                f"error: --service '{args.service}' does not match inventory service "
                f"'{inventory_service}'; check for a typo or scan the correct export",
                file=sys.stderr,
            )
            return 3

    findings = scan_inventory(inventory, args.service)
    print(render_report(args.service, args.inventory, findings))
    return exit_code(findings)


if __name__ == "__main__":
    raise SystemExit(main())
