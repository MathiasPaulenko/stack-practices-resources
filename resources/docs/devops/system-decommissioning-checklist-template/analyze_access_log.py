#!/usr/bin/env python3
"""Group access-log entries by explicit client_id or a stable client fingerprint."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


def client_key(entry: dict[str, Any]) -> str:
    explicit = str(entry.get("client_id", "")).strip()
    if explicit:
        return explicit
    raw = f"{entry.get('ip', '')}|{entry.get('user_agent', '')}"
    return "unknown-" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:10]


def analyze(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for entry in entries:
        grouped[client_key(entry)].append(entry)

    rows = []
    for client, items in grouped.items():
        paths = Counter(str(item.get("path", "")) for item in items)
        rows.append(
            {
                "client": client,
                "requests": len(items),
                "first_seen": min(str(item.get("timestamp", "")) for item in items),
                "last_seen": max(str(item.get("timestamp", "")) for item in items),
                "sample_paths": ", ".join(path for path, _ in paths.most_common(3)),
            }
        )
    return sorted(rows, key=lambda row: (-row["requests"], row["client"]))


def render(rows: list[dict[str, Any]]) -> str:
    lines = [
        f"{'consumer':28} {'req':>5}  {'first seen':20} {'last seen':20} sample paths",
        f"{'-' * 28} {'-' * 5}  {'-' * 20} {'-' * 20} {'-' * 32}",
    ]
    for row in rows:
        lines.append(
            f"{row['client'][:28]:28} {row['requests']:>5}  "
            f"{row['first_seen'][:20]:20} {row['last_seen'][:20]:20} {row['sample_paths']}"
        )
    lines.append("\nTreat clients without an owner as discovery work, not as permission to delete.")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path, help="JSONL access log fixture or export")
    args = parser.parse_args(argv)

    entries = []
    try:
        with args.log.open(encoding="utf-8") as handle:
            for line_number, line in enumerate(handle, start=1):
                if line.strip():
                    try:
                        entries.append(json.loads(line))
                    except json.JSONDecodeError as exc:
                        print(f"error: invalid JSONL at line {line_number}: {exc}", file=sys.stderr)
                        return 64
    except OSError as exc:
        print(f"error: cannot read log: {exc}", file=sys.stderr)
        return 64

    print(render(analyze(entries)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
