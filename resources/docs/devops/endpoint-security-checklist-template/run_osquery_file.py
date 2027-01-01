#!/usr/bin/env python3
"""Run every statement of an osquery SQL file through osqueryi and print a transcript.

Each statement executes exactly as written — this is how the broken legacy
queries produce their real errors and the corrected queries produce real rows.
Host attribution note: osqueryi runs locally, so every row belongs to the
machine the binary runs on.

Usage:
  python run_osquery_file.py queries/endpoint-compliance.sql [--osqueryi PATH]

The osqueryi binary is resolved from --osqueryi, the OSQUERYI environment
variable, or PATH, in that order.
"""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from validate_queries import split_statements


def find_osqueryi(cli_path: str | None) -> str | None:
    if cli_path:
        return cli_path
    env = os.environ.get("OSQUERYI")
    if env:
        return env
    return shutil.which("osqueryi") or shutil.which("osqueryi.exe")


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    cli_osqueryi = None
    for a in sys.argv[1:]:
        if a.startswith("--osqueryi="):
            cli_osqueryi = a.split("=", 1)[1]
    if len(args) != 1:
        print(__doc__)
        return 2

    osqueryi = find_osqueryi(cli_osqueryi)
    if not osqueryi or not Path(osqueryi).exists():
        print("osqueryi not found — pass --osqueryi PATH or set OSQUERYI")
        return 2

    version_out = subprocess.run(
        [osqueryi, "--version"], capture_output=True, text=True
    ).stdout.strip()

    query_file = Path(args[0])
    statements = split_statements(query_file.read_text(encoding="utf-8"))

    print(f"# osquery run transcript")
    print(f"# file: {query_file.name}")
    print(f"# binary: {version_out}")
    print(f"# host platform: {platform.system()} {platform.release()} ({platform.machine()})")
    print(f"# captured: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}")
    print()

    host_os = {"Windows": "windows", "Darwin": "macos", "Linux": "linux"}.get(platform.system(), "")
    failures = 0
    for stmt in statements:
        label = stmt.label or "untagged"
        one_line = " ".join(stmt.sql.split())
        summary = one_line if len(one_line) <= 100 else one_line[:100] + "..."
        print(f"## statement {stmt.index} [{label}] — {summary}")
        if stmt.platforms and host_os and host_os not in stmt.platforms:
            print(f"(skipped — tagged for {sorted(stmt.platforms)}, this host is {host_os})")
            print()
            continue
        result = subprocess.run(
            [osqueryi, "--json", stmt.sql],
            capture_output=True,
            text=True,
            timeout=120,
        )
        output = (result.stdout + result.stderr).strip()
        print(output if output else "(no output)")
        print()
        if result.returncode != 0 or "Error" in output:
            failures += 1

    print(f"# done: {len(statements)} statements, {failures} with errors")
    return 0


if __name__ == "__main__":
    sys.exit(main())
