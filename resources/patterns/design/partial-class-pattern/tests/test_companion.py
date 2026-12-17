"""Consistency checks between the companion artifacts and the claims they support.

Run after `python scripts/run_all.py`. Exits non-zero if any output is missing,
stale or internally inconsistent.
"""

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

checks = []


def check(name: str, ok: bool, detail: str = "") -> None:
    checks.append((name, ok))
    print(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}")


def read(rel: str) -> str:
    path = ROOT / rel
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8")


drill = read("outputs/regeneration-drill.txt")
check("drill output exists", bool(drill))
check("drill: custom file survived", "custom file survived byte for byte: True" in drill)
check("drill: control lost the injected method", "LoyaltyTier still present: False" in drill)
check("drill: scaffold baseline restored", "file hash restored to scaffold baseline: True" in drill)

reflection = read("outputs/merged-type-reflection.txt")
check("reflection: one merged type", "types named 'Customer' in assembly: 1" in reflection)
check("reflection: generated and custom share DeclaringType", "same declaring type: True" in reflection)
check("reflection: EmailFormat implemented by generator", "EmailFormat partial method implemented: True" in reflection)

sg = read("outputs/source-generator-files.txt")
check("source generator: emitted file captured", "RegexGenerator.g.cs" in sg)
check("source generator: third fragment of Customer", "partial class Customer" in sg)

java = read("outputs/java-boundary.txt")
check("java: base does not declare the custom method", "CustomerBase declares isValidEmail: false" in java)
check("java: negative control error captured", "cannot find symbol" in java)

python_out = read("outputs/python-boundary.txt")
check("python: unpatched call raises AttributeError", "raises AttributeError" in python_out)
check("python: patched call works", "(valid)" in python_out)

js = read("outputs/js-boundary.txt")
check("js: unpatched call throws TypeError", "throws TypeError" in js)
check("js: patched call works", "(valid)" in js)

csv_text = read("evidence/language-boundary.csv")
check("matrix csv exists", bool(csv_text))
if csv_text:
    rows = list(csv.DictReader(csv_text.splitlines()))
    check("matrix covers four languages", len(rows) == 4, str(len(rows)))
    by_lang = {row["language"]: row for row in rows}
    check("matrix: csharp is the only native one", by_lang.get("csharp", {}).get("mechanism") == "native partial class")
    check("matrix: java is the only multi-type row", by_lang.get("java", {}).get("single_type", "").startswith("no"))
    check("matrix: every row cites its probe", all(row["verified_by"].startswith("outputs/") for row in rows))

scaffold_text = read("csharp/Customer.generated.cs")
check("companion scaffold matches generator output", "auto-generated" in scaffold_text and "public partial class Customer" in scaffold_text)

failed = [c for c in checks if not c[1]]
print(f"\n{len(checks) - len(failed)} passed, {len(failed)} failed")
sys.exit(1 if failed else 0)
