"""Compatibility wrapper for the rotation lab's batch rewrap migration.

Prefer `python rotation_lab.py rotate ...` for new usage. This file remains so
older references to `migrate_keys.py` still execute a real migration instead of
the placeholder script that previously lived here.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from rotation_lab import RotationInterrupted, rotate_keys


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Rewrap rows to a new encryption key version.")
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--keyring", type=Path, required=True)
    parser.add_argument("--old-version", default="key_v1")
    parser.add_argument("--new-version", default="key_v2")
    parser.add_argument("--batch-size", type=int, default=250)
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        result = rotate_keys(
            args.db,
            args.keyring,
            args.old_version,
            args.new_version,
            batch_size=args.batch_size,
        )
    except RotationInterrupted as exc:
        print(f"interrupted; committed rows={exc.committed} rolled_back={exc.rolled_back}")
        return 2

    print(
        f"committed rows={result.committed} batches={result.batches} "
        f"remaining_{args.old_version}={result.remaining}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
