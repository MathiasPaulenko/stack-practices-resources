from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def iter_events(path: Path):
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            yield json.loads(line)["event"]


def main() -> int:
    parser = argparse.ArgumentParser(description="Query a hash-chained audit-event JSONL file")
    parser.add_argument("file", type=Path)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--actor", help="actor id, for example demo-user-42")
    group.add_argument("--denied", action="store_true", help="show denied events")
    group.add_argument("--resource", help="resource as type:id, for example order:42")
    group.add_argument("--correlation", help="correlation id")
    args = parser.parse_args()

    def matches(event: dict[str, Any]) -> bool:
        if args.actor:
            return event["actor"]["id"] == args.actor
        if args.denied:
            return event["outcome"] == "denied"
        if args.resource:
            resource_type, separator, resource_id = args.resource.partition(":")
            return bool(separator) and event["resource"]["type"] == resource_type and event["resource"]["id"] == resource_id
        return event["correlation_id"] == args.correlation

    found = 0
    for event in iter_events(args.file):
        if matches(event):
            print(canonical_json(event))
            found += 1
    return 0 if found else 1


if __name__ == "__main__":
    sys.exit(main())
