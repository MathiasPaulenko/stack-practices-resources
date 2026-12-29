"""Run source-level mutations against the golden-master corpus and compare oracle sensitivity."""

import hashlib
import importlib.util
import json
import shutil
from pathlib import Path

from oracle import outputs_match

ROOT = Path(__file__).parent
WORK = ROOT / ".mutation-work"
BASELINE_PATH = ROOT / "golden_master.json"
MATRIX_PATH = ROOT / "outputs" / "mutation-matrix.json"
MEASURED_AT = "2026-12-29"
TRACE_ID = "baseline-capture-2026-12-29"
GENERATED_AT = "2026-12-29T00:00:00+00:00"

MUTATIONS = {
    "rounding-half-even": (
        "return int(value + 0.5)",
        "return round(value)",
        "Changes half-cent rounding from half-up to Python's half-even rule.",
    ),
    "tax-before-discount": (
        "round_half_up_cents(taxable_cents * TAX_RATES[region])",
        "round_half_up_cents(subtotal_cents * TAX_RATES[region])",
        "Calculates tax on the subtotal instead of the discounted amount.",
    ),
    "vip-discount-cap-removed": (
        "rate = min(rate, 0.18)",
        "rate = rate",
        "Removes the 18 percent ceiling on VIP discounts.",
    ),
    "status-threshold-lowered": (
        'return "review" if total_cents >= 100000 else "approved"',
        'return "review" if total_cents >= 90000 else "approved"',
        "Moves the review threshold from $1,000 to $900.",
    ),
    "money-format-three-decimals": (
        'return f"{cents / 100:.2f}"',
        'return f"{cents / 100:.3f}"',
        "Prints three decimals while preserving the numeric amount.",
    ),
    "tax-total-line-order-swapped": (
        "f\"tax={money(result['tax_cents'])}\",\n                f\"total={money(result['total_cents'])}\",",
        "f\"total={money(result['total_cents'])}\",\n                f\"tax={money(result['tax_cents'])}\",",
        "Swaps two output lines without changing their values.",
    ),
    "unknown-customer-copy": (
        '"unsupported customer_type"',
        '"unknown customer"',
        "Changes validation copy for an unsupported customer type.",
    ),
}


def load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot import {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write_mutant(name: str, old: str, new: str) -> Path:
    source = (ROOT / "refactored_report.py").read_text(encoding="utf-8")
    if old not in source:
        raise ValueError(f"mutation target not found for {name}")
    mutated = source.replace(old, new, 1)
    path = WORK / f"{name}.py"
    path.write_text(mutated, encoding="utf-8", newline="\n")
    return path


def render_cases(module, cases: list[dict], trace_id: str = TRACE_ID, generated_at: str = GENERATED_AT) -> dict[str, str]:
    return {
        case["id"]: module.render_report(case["input"], trace_id=trace_id, generated_at=generated_at)
        for case in cases
    }


def compare_outputs(baseline_cases: list[dict], candidate_outputs: dict[str, str]) -> dict:
    result = {}
    for mode in ("raw", "scrubbed", "business"):
        changed = [
            case["id"]
            for case in baseline_cases
            if not outputs_match(case["output"], candidate_outputs[case["id"]], mode)
        ]
        changed_set = set(changed)
        strata = {}
        for case in baseline_cases:
            if case["id"] in changed_set:
                strata[case["stratum"]] = strata.get(case["stratum"], 0) + 1
        result[mode] = {
            "changedCases": len(changed),
            "changedPct": round(len(changed) / len(baseline_cases) * 100, 2),
            "suiteDetected": bool(changed),
            "firstChanged": changed[:5],
            "changedByStratum": strata,
        }
    return result


def matrix_rows() -> list[dict]:
    baseline_cases = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))["cases"]
    cases = [{"id": case["id"], "input": case["input"]} for case in baseline_cases]

    WORK.mkdir(exist_ok=True)
    try:
        reference = load_module(ROOT / "refactored_report.py", "reference_report")
        rows = []

        same_outputs = render_cases(reference, cases)
        rows.append(
            {
                "mutation": "baseline-no-mutation",
                "kind": "control",
                "description": "Unmodified implementation with the same injected metadata.",
                "oracles": compare_outputs(baseline_cases, same_outputs),
            }
        )

        noisy_outputs = render_cases(
            reference,
            cases,
            trace_id="verification-run-2026-12-29",
            generated_at="2026-12-29T01:00:00+00:00",
        )
        rows.append(
            {
                "mutation": "uncontrolled-metadata-no-mutation",
                "kind": "noise-control",
                "description": "Unmodified implementation, but trace_id and generated_at differ between capture and verification.",
                "oracles": compare_outputs(baseline_cases, noisy_outputs),
            }
        )

        for name, (old, new, description) in MUTATIONS.items():
            mutant_path = write_mutant(name, old, new)
            module = load_module(mutant_path, f"mutant_{name.replace('-', '_')}")
            outputs = render_cases(module, cases)
            rows.append(
                {
                    "mutation": name,
                    "kind": "mutation",
                    "description": description,
                    "oracles": compare_outputs(baseline_cases, outputs),
                }
            )
        return rows
    finally:
        shutil.rmtree(WORK, ignore_errors=True)


def payload(rows: list[dict]) -> dict:
    case_count = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))["methodology"]["caseCount"]
    canonical = json.dumps(rows, sort_keys=True, separators=(",", ":"))
    return {
        "methodology": {
            "measuredAt": MEASURED_AT,
            "caseCount": case_count,
            "oracleModes": {
                "raw": "Byte-for-byte stdout equality.",
                "scrubbed": "Stdout equality after masking trace_id and generated_at.",
                "business": "Canonical key/value projection that ignores metadata, line order, and numeric formatting but preserves values.",
            },
            "mutantExecution": "Each mutant is a small localized source transformation of refactored_report.py, imported once and run over the fixed corpus.",
        },
        "rows": rows,
        "sha256": hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
    }


def write_markdown(data: dict) -> None:
    lines = [
        "# Mutation matrix",
        "",
        f"Measured {MEASURED_AT} over {data['methodology']['caseCount']} corpus cases.",
        "",
        "| Mutation/control | Raw changed | Scrubbed changed | Business changed | Meaning |",
        "|---|---:|---:|---:|---|",
    ]
    for row in data["rows"]:
        lines.append(
            "| {mutation} | {raw}% | {scrubbed}% | {business}% | {description} |".format(
                mutation=row["mutation"],
                raw=row["oracles"]["raw"]["changedPct"],
                scrubbed=row["oracles"]["scrubbed"]["changedPct"],
                business=row["oracles"]["business"]["changedPct"],
                description=row["description"],
            )
        )
    lines.append("")
    (ROOT / "outputs" / "mutation-matrix.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")


def main() -> int:
    if not BASELINE_PATH.exists():
        raise SystemExit("golden_master.json is missing; run golden_master.py capture first")
    rows = matrix_rows()
    data = payload(rows)
    MATRIX_PATH.parent.mkdir(exist_ok=True)
    MATRIX_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    write_markdown(data)
    print(f"wrote mutation matrix with {len(rows)} rows")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
