"""Run the pricing TDD replay in a compact terminal format for video capture."""

from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
import time
from pathlib import Path

from replay_tdd_cycles import (
    CYCLES,
    CYCLE_DETAILS,
    copy_implementation,
    run_pytest,
    tests_in_suite,
)

RED = "\033[31mRED  \033[0m"
GREEN = "\033[32mGREEN\033[0m"
MUTED = "\033[90m"
RESET = "\033[0m"


def short_red_kind(kind: str) -> str:
    if kind.startswith("import error"):
        return "import error"
    if kind.startswith("missing validation"):
        return "missing validation"
    if kind.startswith("off-by-one"):
        return "off-by-one assertion"
    if kind.startswith("ordering regression"):
        return "ordering regression"
    return "assertion failure"


def plural(count: int, singular: str, plural_form: str) -> str:
    return singular if count == 1 else plural_form


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--pace",
        type=float,
        default=0.0,
        help="seconds to pause between visible red and green beats",
    )
    args = parser.parse_args()

    failures: list[str] = []
    previous_green: Path | None = None

    print("TDD replay: order pricing")
    print(f"{MUTED}10 real pytest cycles · plugin autoload disabled{RESET}")
    print()
    time.sleep(args.pace)

    for number in range(1, 11):
        cycle_dir = CYCLES / f"cycle-{number:02d}"
        test_file = cycle_dir / "test_order_pricing.py"
        green_file = cycle_dir / "order_pricing.green.py"

        with tempfile.TemporaryDirectory(prefix="tdd-visual-") as tmp:
            workdir = Path(tmp)
            shutil.copyfile(test_file, workdir / "test_order_pricing.py")

            copy_implementation(previous_green, workdir)
            red_code, _red_output = run_pytest(workdir)
            red_kind = short_red_kind(CYCLE_DETAILS[number]["red_kind"])
            print(f"{number:02d} {RED} exit {red_code}  {red_kind}")
            time.sleep(args.pace)

            copy_implementation(green_file, workdir)
            green_code, _green_output = run_pytest(workdir)
            count = tests_in_suite(number)
            print(
                f"   {GREEN} exit {green_code}  "
                f"{count} {plural(count, 'test', 'tests')} passed"
            )
            time.sleep(args.pace)

        if red_code == 0:
            failures.append(f"cycle {number:02d}: red stage unexpectedly passed")
        if green_code != 0:
            failures.append(f"cycle {number:02d}: green stage failed")
        previous_green = green_file

    print()
    if failures:
        for failure in failures:
            print(failure, file=sys.stderr)
        return 1

    print("10/10 cycles: every red failed, every green passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
