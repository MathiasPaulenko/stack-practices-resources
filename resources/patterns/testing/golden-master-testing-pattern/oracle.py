"""Comparison oracles used by the golden-master laboratory."""

import hashlib
import json
from decimal import Decimal

METADATA_KEYS = {"trace_id", "generated_at"}
MONEY_KEYS = {"subtotal", "discount", "tax", "total"}


def scrub_metadata(output: str) -> str:
    lines = []
    for line in output.splitlines():
        key = line.split("=", 1)[0] if "=" in line else ""
        if key in METADATA_KEYS:
            lines.append(f"{key}=<scrubbed>")
        else:
            lines.append(line)
    return "\n".join(lines) + "\n"


def business_projection(output: str) -> dict[str, str]:
    projection: dict[str, str] = {}
    for line in output.splitlines():
        if line == "INVOICE REPORT":
            projection["document"] = line
            continue
        if "=" not in line:
            projection[line] = line
            continue
        key, value = line.split("=", 1)
        if key in METADATA_KEYS:
            continue
        if key in MONEY_KEYS:
            projection[key] = format(Decimal(value).normalize(), "f")
        else:
            projection[key] = value
    return projection


def business_hash(output: str) -> str:
    canonical = json.dumps(business_projection(output), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def outputs_match(baseline: str, candidate: str, mode: str) -> bool:
    if mode == "raw":
        return baseline == candidate
    if mode == "scrubbed":
        return scrub_metadata(baseline) == scrub_metadata(candidate)
    if mode == "business":
        return business_projection(baseline) == business_projection(candidate)
    raise ValueError(f"unknown oracle mode: {mode}")
