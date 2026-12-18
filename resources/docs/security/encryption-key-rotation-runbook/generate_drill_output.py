"""Regenerate drill-output.txt from a real run of rotation_lab.py."""

from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LAB = ROOT / "rotation_lab.py"
OUTPUT = ROOT / "drill-output.txt"


def run_drill() -> str:
    lines: list[str] = []

    def run(display_args: list[str], expected_codes: set[int] | None = None) -> None:
        expected_codes = expected_codes or {0}
        command = [sys.executable, str(LAB), *display_args]
        result = subprocess.run(
            command,
            cwd=workdir,
            text=True,
            capture_output=True,
            check=False,
        )
        lines.append("$ python rotation_lab.py " + " ".join(display_args))
        if result.stdout.strip():
            lines.extend(result.stdout.strip().splitlines())
        if result.stderr.strip():
            lines.extend(result.stderr.strip().splitlines())
        if result.returncode not in expected_codes:
            raise RuntimeError(
                f"command failed unexpectedly ({result.returncode}): {' '.join(display_args)}"
            )
        lines.append("")

    with tempfile.TemporaryDirectory() as tmp:
        workdir = Path(tmp)

        run(["init", "--db", "drill.db", "--keyring", "drill-keyring.json", "--records", "1000"])
        run(
            [
                "rotate",
                "--db",
                "drill.db",
                "--keyring",
                "drill-keyring.json",
                "--old-version",
                "key_v1",
                "--new-version",
                "key_v2",
                "--batch-size",
                "250",
                "--stop-after",
                "400",
            ],
            expected_codes={2},
        )
        run(["status", "--db", "drill.db"])
        run(
            [
                "retire",
                "--db",
                "drill.db",
                "--keyring",
                "drill-keyring.json",
                "--version",
                "key_v1",
            ],
            expected_codes={1},
        )
        run(
            [
                "rotate",
                "--db",
                "drill.db",
                "--keyring",
                "drill-keyring.json",
                "--old-version",
                "key_v1",
                "--new-version",
                "key_v2",
                "--batch-size",
                "250",
            ]
        )
        run(["verify", "--db", "drill.db", "--keyring", "drill-keyring.json", "--sample", "5"])
        run(
            [
                "retire",
                "--db",
                "drill.db",
                "--keyring",
                "drill-keyring.json",
                "--version",
                "key_v1",
            ]
        )

        lines.append("# Forced early retirement drill — unsafe on purpose")
        lines.append("")
        run(["init", "--db", "early.db", "--keyring", "early-keyring.json", "--records", "10"])
        run(
            [
                "rotate",
                "--db",
                "early.db",
                "--keyring",
                "early-keyring.json",
                "--old-version",
                "key_v1",
                "--new-version",
                "key_v2",
                "--batch-size",
                "4",
                "--stop-after",
                "6",
            ],
            expected_codes={2},
        )
        run(["status", "--db", "early.db"])
        run(
            [
                "retire",
                "--db",
                "early.db",
                "--keyring",
                "early-keyring.json",
                "--version",
                "key_v1",
                "--force",
            ]
        )
        run(["verify", "--db", "early.db", "--keyring", "early-keyring.json", "--sample", "6"], expected_codes={1})

        lines.append("# JWKS overlap calculation")
        lines.append("")
        run(
            [
                "jwks-overlap",
                "--cache-ttl",
                "300",
                "--token-lifetime",
                "900",
                "--clock-skew",
                "60",
            ]
        )

    return "\n".join(lines).rstrip() + "\n"


def main() -> int:
    OUTPUT.write_text(run_drill(), encoding="utf-8")
    print(f"wrote {OUTPUT.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
