"""Targeted mutation testing of the Order aggregate invariant suite.

Why hand-written mutants instead of mutmut/cosmic-ray: mutmut 3.x
cannot parse Python 3.15 sources (its mutant-generation worker dies
in parso, reproducibly, even with --max-children 1). Curated mutants
turn that limitation into a feature: every mutant below maps one-to-one
to a documented invariant, so the kill matrix reads as a direct answer
to "does the suite catch a violation of THIS rule?".

Method: copy the aggregate to a temp directory, apply one exact-string
mutation, run the real pytest suite against it, record the outcome.
A mutant is KILLED when any test fails and SURVIVOR when the suite
stays green — meaning the behavior change is invisible to the tests.

Run: python run_mutation.py
"""
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

PYTHON_DIR = Path(__file__).resolve().parent.parent / "python"
SOURCE = PYTHON_DIR / "order_aggregate.py"
TESTS = PYTHON_DIR / "test_order_aggregate.py"


@dataclass
class Mutant:
    mutant_id: str
    invariant: str
    description: str
    original: str
    replacement: str


MUTANTS = [
    Mutant(
        "M01", "confirmed orders are closed",
        "drop the status guard in add_line",
        "if self._status != OrderStatus.PENDING:\n            raise InvalidOperation",
        "if False:\n            raise InvalidOperation",
    ),
    Mutant(
        "M02", "confirmed orders are closed",
        "accept CONFIRMED and reject PENDING (inverted guard)",
        "if self._status != OrderStatus.PENDING:",
        "if self._status == OrderStatus.PENDING:",
    ),
    Mutant(
        "M03", "line count is bounded",
        "invert the max-lines comparison",
        "if len(self._lines) >= MAX_LINES_PER_ORDER:",
        "if len(self._lines) < MAX_LINES_PER_ORDER:",
    ),
    Mutant(
        "M04", "quantity is positive",
        "accept zero quantity (boundary slipped by one)",
        "if quantity <= 0:",
        "if quantity < 0:",
    ),
    Mutant(
        "M05", "one currency per order",
        "drop the currency consistency check in add_line",
        "if self._lines and unit_price.currency != self._lines[0].unit_price.currency:",
        "if False and unit_price.currency != self._lines[0].unit_price.currency:",
    ),
    Mutant(
        "M06", "one currency per money operation",
        "drop the currency check in Money.add",
        "if self.currency != other.currency:",
        "if False:",
    ),
    Mutant(
        "M07", "empty orders cannot confirm",
        "drop the empty-order guard",
        "if not self._lines:\n            raise DomainException(\"Cannot confirm an empty order\")",
        "if False:\n            raise DomainException(\"Cannot confirm an empty order\")",
    ),
    Mutant(
        "M08", "total must be positive to confirm",
        "invert the total sign check",
        "if self.total().amount <= 0:",
        "if self.total().amount > 0:",
    ),
    Mutant(
        "M09", "confirmation publishes an event",
        "confirm registers the event on a throwaway list",
        "        self._events.append(\n            OrderConfirmed(",
        "        ([].append)(\n            OrderConfirmed(",
    ),
    Mutant(
        "M10", "events drain exactly once",
        "pull_events returns events without draining",
        "        events = self._events\n        self._events = []\n        return events",
        "        events = self._events\n        return events",
    ),
    Mutant(
        "M11", "confirmed orders cannot cancel",
        "drop the cancel guard",
        "if self._status == OrderStatus.CONFIRMED:\n            raise InvalidOperation(\"Cannot cancel a confirmed order\")",
        "if False:\n            raise InvalidOperation(\"Cannot cancel a confirmed order\")",
    ),
    Mutant(
        "M12", "total is derived from all lines",
        "total() ignores every line after the first",
        "        for line in self._lines[1:]:\n            result = result.add(line.total())",
        "        for line in []:\n            result = result.add(line.total())",
    ),
    Mutant(
        "M13", "exception type carries meaning",
        "raise the wrong exception type for confirmed-order modification",
        "raise InvalidOperation(\"Cannot modify a confirmed order\")",
        "raise DomainException(\"Cannot modify a confirmed order\")",
    ),
    Mutant(
        "M14", "exception messages carry meaning",
        "change only the message text, keep the type",
        "raise InvalidOperation(\"Cannot modify a confirmed order\")",
        "raise InvalidOperation(\"Order already confirmed, sorry\")",
    ),
    Mutant(
        "M15", "events know when they happened",
        "confirmed_at loses its timezone",
        "datetime.now(timezone.utc)",
        "datetime.now()",
    ),
]


def apply_mutation(source: str, mutant: Mutant) -> str:
    if mutant.original not in source:
        raise ValueError(f"{mutant.mutant_id}: pattern not found in source")
    return source.replace(mutant.original, mutant.replacement, 1)


def run_mutant(mutant: Mutant, workdir: Path) -> str:
    source = SOURCE.read_text(encoding="utf-8")
    mutated = apply_mutation(source, mutant)
    target = workdir / "order_aggregate.py"
    target.write_text(mutated, encoding="utf-8")
    shutil.copy(TESTS, workdir / "test_order_aggregate.py")
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "test_order_aggregate.py", "-x", "-q",
         "--no-header", "-p", "no:cacheprovider"],
        cwd=workdir,
        capture_output=True,
        text=True,
        timeout=120,
    )
    output = result.stdout + result.stderr
    if result.returncode == 0:
        return "SURVIVOR", output
    return "KILLED", output


def first_failure(output: str) -> str:
    for line in output.splitlines():
        if line.startswith("FAILED"):
            return line.strip()
    for line in output.splitlines():
        if "failed" in line and "passed" in line:
            return line.strip()
    return "(no failure line captured)"


def paint(text: str, code: str, enabled: bool) -> str:
    return f"[{code}m{text}[0m" if enabled else text


def main() -> int:
    color = sys.stdout.isatty()
    print(f"Targeted mutation run — {len(MUTANTS)} mutants, one per experiment")
    print(f"Source under mutation: python/{SOURCE.name}")
    print(f"Test suite: python/{TESTS.name}")
    print()

    killed, survivors, errors = [], [], []
    rows = []
    for mutant in MUTANTS:
        with tempfile.TemporaryDirectory() as tmp:
            try:
                verdict, output = run_mutant(mutant, Path(tmp))
            except Exception as exc:  # harness failure, not a test outcome
                errors.append((mutant, str(exc)))
                print(f"{mutant.mutant_id}  ERROR    {exc}")
                continue
        detail = ""
        if verdict != "SURVIVOR" and "--verbose" in sys.argv:
            detail = f"  ({first_failure(output)[:70]})"
        padded = f"{verdict:<9}"
        colored = paint(padded, "32" if verdict == "KILLED" else "33", color)
        print(f"{mutant.mutant_id}  {colored} {mutant.description}{detail}")
        rows.append((mutant, verdict))
        (survivors if verdict == "SURVIVOR" else killed).append(mutant)

    total = len(rows)
    print()
    print(f"Killed:    {len(killed)}/{total}")
    print(f"Survived:  {len(survivors)}/{total}")
    print(f"Errors:    {len(errors)}/{total}")
    if total:
        print(f"Mutation score: {len(killed) / total:.0%}")
    if survivors:
        print()
        print("Survivors — behavior changes the suite cannot see:")
        for mutant in survivors:
            print(f"  {mutant.mutant_id} [{mutant.invariant}] {mutant.description}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
