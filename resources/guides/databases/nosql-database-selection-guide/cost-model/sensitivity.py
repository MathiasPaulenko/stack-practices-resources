#!/usr/bin/env python3
"""Quantify how sensitive the DynamoDB cost model is to single-input changes.

Each scenario copies the example envelope, changes exactly one input, and recomputes
the same formulas used by calculate_costs.py. The output feeds the tornado chart in
the guide: it answers "which assumptions actually move the monthly cost" with numbers
instead of adjectives.
"""

import argparse
import copy
import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]

spec = importlib.util.spec_from_file_location("calculate_costs", ROOT / "cost-model" / "calculate_costs.py")
calc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(calc)

# Each scenario varies exactly one envelope field. Low/high are chosen to cross a real
# pricing boundary or to bracket a plausible operating range, not to be symmetrical.
SCENARIOS = [
    {
        "id": "average_item_kb",
        "path": ["object_shape", "average_item_kb"],
        "baseline": 1.2,
        "low": 0.9,
        "high": 2.1,
        "label_en": "average item size",
        "label_es": "tamaño medio del item",
        "unit": "KB",
        "note": "DynamoDB rounds write units up to whole KB: 0.9 KB costs 1 WRU, 1.2 KB costs 2, 2.1 KB costs 3.",
    },
    {
        "id": "gsi_projected_item_kb",
        "path": ["object_shape", "dynamodb_gsi_projected_item_kb"],
        "baseline": 0.25,
        "low": 0.0,
        "high": 0.5,
        "label_en": "GSI projection size",
        "label_es": "tamaño proyectado del GSI",
        "unit": "KB",
        "note": "GSI storage scales with the projected bytes: 0 KB removes the 42 GB index copy, 0.5 KB doubles it to 84 GB.",
    },
    {
        "id": "strong_read_fraction",
        "path": ["correctness", "strong_read_fraction"],
        "baseline": 0.1,
        "low": 0.0,
        "high": 0.5,
        "label_en": "strong-read fraction",
        "label_es": "fracción de lecturas fuertes",
        "unit": "fraction",
        "note": "Strongly consistent reads cost double the read units of eventually consistent ones.",
    },
    {
        "id": "storage_gb",
        "path": ["economics", "storage_gb"],
        "baseline": 200,
        "low": 100,
        "high": 400,
        "label_en": "steady-state storage",
        "label_es": "almacenamiento steady-state",
        "unit": "GB",
        "note": "Retention changes scale both ordinary storage and the PITR meter.",
    },
]


def set_path(obj, path, value):
    target = obj
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    return obj


def scenario_envelope(envelope, scenario, value):
    mutated = copy.deepcopy(envelope)
    set_path(mutated, scenario["path"], value)
    if scenario["id"] == "gsi_projected_item_kb":
        # The example keeps a full second copy of the projected attributes. Scaling the
        # projection scales that copy linearly; 0 KB means no GSI at all.
        mutated["object_shape"]["dynamodb_gsi_count"] = 0 if value == 0 else 1
        mutated["object_shape"]["dynamodb_gsi_storage_gb"] = round(42 * (value / scenario["baseline"]), 1) if value else 0
    return mutated


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--envelope", default=str(ROOT / "workload-envelope.example.yml"))
    parser.add_argument("--prices", default=str(ROOT / "cost-model" / "prices.json"))
    parser.add_argument("--output", default=str(ROOT / "results" / "cost-sensitivity.json"))
    args = parser.parse_args()

    envelope = yaml.safe_load(Path(args.envelope).read_text(encoding="utf-8"))
    prices = json.loads(Path(args.prices).read_text(encoding="utf-8"))

    baseline_ddb = calc.dynamodb_costs(envelope, prices)
    baseline_total = baseline_ddb["on_demand"]["total"]
    baseline_provisioned = baseline_ddb["provisioned_average_plus_20pct"]["total"]

    rows = []
    for scenario in SCENARIOS:
        variants = {}
        for direction in ["low", "high"]:
            mutated = scenario_envelope(envelope, scenario, scenario[direction])
            ddb = calc.dynamodb_costs(mutated, prices)
            variants[direction] = {
                "input_value": scenario[direction],
                "on_demand_total": ddb["on_demand"]["total"],
                "on_demand_delta": round(ddb["on_demand"]["total"] - baseline_total, 2),
                "provisioned_average_total": ddb["provisioned_average_plus_20pct"]["total"],
                "write_units_per_write": ddb["write_units_per_write"],
                "read_units_per_read": ddb["read_units_per_read"],
            }
        rows.append({
            "id": scenario["id"],
            "label_en": scenario["label_en"],
            "label_es": scenario["label_es"],
            "unit": scenario["unit"],
            "baseline_input": scenario["baseline"],
            "note": scenario["note"],
            **variants,
        })

    output = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "purpose": "one-at-a-time input sensitivity of the DynamoDB cost model; same formulas and prices as cost-report.json",
        "baseline": {
            "on_demand_total": baseline_total,
            "provisioned_average_total": baseline_provisioned,
        },
        "scenarios": rows,
        "interpretation": "Deltas measure cost sensitivity only. They say nothing about whether a configuration can carry the load.",
    }

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {out_path}")
    print(json.dumps({
        "baseline": baseline_total,
        "largest_swing": max(rows, key=lambda r: abs(r["low"]["on_demand_delta"]) + abs(r["high"]["on_demand_delta"]))["id"],
    }, indent=2))


if __name__ == "__main__":
    main()
