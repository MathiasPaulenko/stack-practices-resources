"""Replay the pricing TDD cycles and verify that every red turns green."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CYCLES = ROOT / "cycles" / "python"
EVIDENCE = ROOT / "evidence"
DATA = ROOT / "data"

CYCLE_DETAILS = {
    1: {
        "behavior_added": "An empty order totals zero cents.",
        "red_kind": "import error: the production module does not exist yet",
        "green_change": "Create the smallest public API and return zero.",
    },
    2: {
        "behavior_added": "Line item totals are unit price times quantity.",
        "red_kind": "assertion failure: the empty-order implementation still returns zero",
        "green_change": "Sum unit price multiplied by quantity.",
    },
    3: {
        "behavior_added": "Negative prices or quantities are rejected.",
        "red_kind": "missing validation: invalid input produces a negative total",
        "green_change": "Reject negative line-item amounts before calculating.",
    },
    4: {
        "behavior_added": "SAVE10 takes ten percent off the subtotal.",
        "red_kind": "assertion failure: no discount is applied",
        "green_change": "Apply the hard-coded ten percent discount requested by the test.",
    },
    5: {
        "behavior_added": "Percentage discounts round half-up to whole cents.",
        "red_kind": "off-by-one assertion failure: integer division floors the discount",
        "green_change": "Round fractional cents half-up instead of truncating them.",
    },
    6: {
        "behavior_added": "Unknown discount codes do not change the total.",
        "red_kind": "assertion failure: the hard-coded implementation discounts every code",
        "green_change": "Look up SAVE10 explicitly and treat unknown codes as no discount.",
    },
    7: {
        "behavior_added": "SAVE20CAPPED cannot discount more than 2,500 cents.",
        "red_kind": "assertion failure: the new code is unknown, so no discount is applied",
        "green_change": "Add the second discount rule and enforce its cap.",
    },
    8: {
        "behavior_added": "Tax rounds half-up to whole cents.",
        "red_kind": "assertion failure: the tax argument is ignored",
        "green_change": "Add the smallest tax calculation that passes the no-discount case.",
    },
    9: {
        "behavior_added": "Tax is calculated after the discount, not before it.",
        "red_kind": "ordering regression: tax is still calculated on the pre-discount subtotal",
        "green_change": "Calculate tax from the discounted amount, then extract discount and tax helpers while green.",
    },
    10: {
        "behavior_added": "Negative tax rates are rejected.",
        "red_kind": "missing validation: a negative tax rate is accepted",
        "green_change": "Reject negative tax rates before calculating.",
    },
}


def run_pytest(workdir: Path) -> tuple[int, str]:
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "--tb=short", "test_order_pricing.py"],
        cwd=workdir,
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )
    output = result.stdout + result.stderr
    output = output.replace(str(workdir), "<cycle-workdir>")
    output = re.sub(r"in \d+\.\d+s", "in <elapsed>s", output)
    output = re.sub(r"0x[0-9A-Fa-f]+", "<object-address>", output)
    return result.returncode, output.strip() + "\n"


def copy_implementation(source: Path | None, workdir: Path) -> None:
    target = workdir / "order_pricing.py"
    if target.exists():
        target.unlink()
    if source is not None:
        shutil.copyfile(source, target)


def tests_in_suite(number: int) -> int:
    return number + (1 if number >= 3 else 0)


def main() -> int:
    EVIDENCE.mkdir(exist_ok=True)
    DATA.mkdir(exist_ok=True)
    final_impl = (ROOT / "python" / "order_pricing.py").read_bytes()
    final_snapshot = (CYCLES / "cycle-10" / "order_pricing.green.py").read_bytes()
    final_tests = (ROOT / "python" / "test_order_pricing.py").read_bytes()
    final_test_snapshot = (CYCLES / "cycle-10" / "test_order_pricing.py").read_bytes()
    records = []
    failures = []
    previous_green = None

    for number in range(1, 11):
        cycle_dir = CYCLES / f"cycle-{number:02d}"
        test_file = cycle_dir / "test_order_pricing.py"
        green_file = cycle_dir / "order_pricing.green.py"

        with tempfile.TemporaryDirectory(prefix="tdd-cycle-") as tmp:
            workdir = Path(tmp)
            shutil.copyfile(test_file, workdir / "test_order_pricing.py")

            copy_implementation(previous_green, workdir)
            red_code, red_output = run_pytest(workdir)
            (EVIDENCE / f"cycle-{number:02d}-red.txt").write_text(
                f"$ python -m pytest -q --tb=short test_order_pricing.py\nexit={red_code}\n\n{red_output}",
                encoding="utf-8",
                newline="\n",
            )

            copy_implementation(green_file, workdir)
            green_code, green_output = run_pytest(workdir)
            (EVIDENCE / f"cycle-{number:02d}-green.txt").write_text(
                f"$ python -m pytest -q --tb=short test_order_pricing.py\nexit={green_code}\n\n{green_output}",
                encoding="utf-8",
                newline="\n",
            )

        if red_code == 0:
            failures.append(f"cycle {number:02d}: red stage unexpectedly passed")
        if green_code != 0:
            failures.append(f"cycle {number:02d}: green stage failed")

        test_count = tests_in_suite(number)
        records.append(
            {
                "cycle": number,
                **CYCLE_DETAILS[number],
                "tests_in_suite": test_count,
                "red_exit_code": red_code,
                "green_exit_code": green_code,
                "artifacts": {
                    "test_snapshot": f"cycles/python/cycle-{number:02d}/test_order_pricing.py",
                    "green_implementation": f"cycles/python/cycle-{number:02d}/order_pricing.green.py",
                    "red_output": f"evidence/cycle-{number:02d}-red.txt",
                    "green_output": f"evidence/cycle-{number:02d}-green.txt",
                },
            }
        )
        previous_green = green_file

    if final_impl != final_snapshot:
        failures.append("python/order_pricing.py differs from cycle-10/order_pricing.green.py")
    if final_tests != final_test_snapshot:
        failures.append("python/test_order_pricing.py differs from cycle-10/test_order_pricing.py")

    payload = {
        "artifact": "order-pricing-tdd-cycles",
        "methodology": {
            "date": "2026-12-16",
            "runner": "pytest 9.2.0 on Python 3.15.2",
            "meaning": "Replayable executable snapshots of the TDD sequence. Red output is produced by the previous green implementation plus the next test; green output is produced by the minimal implementation snapshot for that cycle. These are not human coding-time measurements.",
        },
        "cycles": records,
    }
    (DATA / "cycle-log.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )

    lines = ["TDD cycle replay", "================", ""]
    for record in records:
        lines.append(
            f"cycle {record['cycle']:02d}: red exit {record['red_exit_code']} -> "
            f"green exit {record['green_exit_code']} ({record['tests_in_suite']} tests)"
        )
    lines.append("")
    lines.append("Expected shape: every red exit is non-zero and every green exit is zero.")
    (EVIDENCE / "replay-summary.txt").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")

    if failures:
        for failure in failures:
            print(failure, file=sys.stderr)
        return 1

    print("10 cycles replayed: every red failed and every green passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
