#!/usr/bin/env python3
"""Calculate DynamoDB, Atlas, and self-hosted Cassandra costs from a workload envelope.

The output is a decision input, not a quote. It keeps every formula explicit so the
assumptions can be challenged before a database is shortlisted.
"""

import argparse
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
HOURS_PER_MONTH = 730


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def money(value):
    return round(value, 2)


def ceil_units(size_kb, unit_kb):
    return max(1, math.ceil(size_kb / unit_kb))


def dynamodb_costs(envelope, prices, writes_per_month=None, reads_per_month=None, apply_free_tier=False):
    demand = envelope["demand"]
    obj = envelope["object_shape"]
    correctness = envelope["correctness"]
    econ = envelope["economics"]
    ddb = prices["dynamodb"]

    writes = demand["logical_writes_per_month"] if writes_per_month is None else writes_per_month
    reads = demand["logical_reads_per_month"] if reads_per_month is None else reads_per_month

    base_write_units_per_write = ceil_units(obj["average_item_kb"], ddb["write_unit_kb"])
    gsi_count = obj.get("dynamodb_gsi_count", 0)
    gsi_projected_kb = obj.get("dynamodb_gsi_projected_item_kb", 0)
    gsi_write_units_per_write = gsi_count * ceil_units(gsi_projected_kb, ddb["write_unit_kb"]) if gsi_projected_kb else 0
    write_units_per_write = base_write_units_per_write + gsi_write_units_per_write
    base_read_units = ceil_units(obj["average_item_kb"], ddb["read_unit_kb"])
    strong_fraction = correctness["strong_read_fraction"]
    read_units_per_read = base_read_units * (strong_fraction + (1 - strong_fraction) * 0.5)

    write_units = writes * write_units_per_write
    read_units = reads * read_units_per_read
    base_storage_gb = econ["storage_gb"]
    index_storage_gb = obj.get("dynamodb_gsi_storage_gb", 0)
    storage_gb = base_storage_gb + index_storage_gb
    billable_storage = max(0, storage_gb - (ddb["free_tier_storage_gb"] if apply_free_tier else 0))
    # AWS prices PITR on table data plus local secondary indexes. GSIs still
    # incur write/storage charges, but they are not part of that PITR meter.
    pitr_storage_gb = base_storage_gb

    on_demand_breakdown = {
        "writes": write_units / 1_000_000 * ddb["on_demand_write_per_million_wru"],
        "reads": read_units / 1_000_000 * ddb["on_demand_read_per_million_rru"],
        "storage": billable_storage * ddb["standard_storage_gb_month"],
        "pitr": pitr_storage_gb * ddb["pitr_gb_month"],
    }

    seconds = demand["seconds_per_month"]
    average_wcu = write_units / seconds
    average_rcu = read_units / seconds
    peak_wcu = average_wcu * demand["write_peak_factor"]
    peak_rcu = average_rcu * demand["read_peak_factor"]
    headroom_wcu = average_wcu * 1.2
    headroom_rcu = average_rcu * 1.2
    provisioned_average_breakdown = {
        "write_capacity": headroom_wcu * ddb["provisioned_wcu_hour"] * HOURS_PER_MONTH,
        "read_capacity": headroom_rcu * ddb["provisioned_rcu_hour"] * HOURS_PER_MONTH,
        "storage": billable_storage * ddb["standard_storage_gb_month"],
        "pitr": pitr_storage_gb * ddb["pitr_gb_month"],
    }
    provisioned_peak_breakdown = {
        "write_capacity": peak_wcu * ddb["provisioned_wcu_hour"] * HOURS_PER_MONTH,
        "read_capacity": peak_rcu * ddb["provisioned_rcu_hour"] * HOURS_PER_MONTH,
        "storage": billable_storage * ddb["standard_storage_gb_month"],
        "pitr": pitr_storage_gb * ddb["pitr_gb_month"],
    }

    return {
        "base_write_units_per_write": base_write_units_per_write,
        "gsi_write_units_per_write": gsi_write_units_per_write,
        "write_units_per_write": write_units_per_write,
        "base_storage_gb": base_storage_gb,
        "index_storage_gb": index_storage_gb,
        "billable_storage_gb": storage_gb,
        "pitr_storage_gb": pitr_storage_gb,
        "pitr_storage_note": "PITR is priced on table data plus local secondary indexes; this envelope models no LSIs, so GSI storage is excluded from the PITR meter.",
        "read_units_per_read": round(read_units_per_read, 3),
        "monthly_write_units": int(write_units),
        "monthly_read_units": int(read_units),
        "provisioned_average_wcu": round(average_wcu, 2),
        "provisioned_average_rcu": round(average_rcu, 2),
        "provisioned_peak_wcu": round(peak_wcu, 2),
        "provisioned_peak_rcu": round(peak_rcu, 2),
        "on_demand": {
            "breakdown": {k: money(v) for k, v in on_demand_breakdown.items()},
            "total": money(sum(on_demand_breakdown.values())),
        },
        "provisioned_average_plus_20pct": {
            "breakdown": {k: money(v) for k, v in provisioned_average_breakdown.items()},
            "total": money(sum(provisioned_average_breakdown.values())),
            "interpretation": "lower bound if the average is correctly forecast and peaks are brief or absorbed by auto scaling",
        },
        "provisioned_peak_sized_upper_bound": {
            "breakdown": {k: money(v) for k, v in provisioned_peak_breakdown.items()},
            "total": money(sum(provisioned_peak_breakdown.values())),
            "interpretation": "upper bound if peak capacity must be provisioned for the whole month",
        },
    }


def mongodb_costs(envelope, prices):
    storage_gb = envelope["economics"]["storage_gb"]
    atlas = prices["mongodb_atlas"]
    compute = atlas["m30_200gb_effective_hour"] * HOURS_PER_MONTH
    backup = storage_gb * atlas["backup_gb_month_lowest_aws"]
    return {
        "assumed_configuration": "Atlas M30 at 200 GB, using the documented effective hourly example",
        "breakdown": {
            "cluster": money(compute),
            "backup": money(backup),
        },
        "total": money(compute + backup),
        "excluded": ["data transfer", "support plan", "additional regions", "labor", "storage above the modeled configuration"],
    }


def cassandra_costs(envelope, prices):
    storage_gb = envelope["economics"]["storage_gb"]
    cass = prices["cassandra_self_hosted_ec2"]
    nodes = 3
    replication_factor = 3
    compute = nodes * cass["i4i_xlarge_hour"] * HOURS_PER_MONTH
    backup = storage_gb * replication_factor * cass["ebs_gp3_gb_month"]
    return {
        "assumed_configuration": "3 x i4i.xlarge, replication factor 3",
        "breakdown": {
            "compute": money(compute),
            "backup_proxy": money(backup),
        },
        "total": money(compute + backup),
        "excluded": ["labor", "network egress", "object-store backup API calls", "spare nodes", "multi-region replication"],
    }


def sweep(envelope, prices):
    read_ratio = envelope["demand"]["logical_reads_per_month"] / envelope["demand"]["logical_writes_per_month"]
    points = []
    for writes in [10_000_000, 30_000_000, 100_000_000, 300_000_000, 1_000_000_000, 2_000_000_000, 5_000_000_000]:
        reads = int(writes * read_ratio)
        ddb = dynamodb_costs(envelope, prices, writes, reads)
        mongo = mongodb_costs(envelope, prices)
        cass = cassandra_costs(envelope, prices)
        points.append({
            "writes_per_month": writes,
            "reads_per_month": reads,
            "dynamodb_on_demand": ddb["on_demand"]["total"],
            "dynamodb_provisioned_average_plus_20pct": ddb["provisioned_average_plus_20pct"]["total"],
            "dynamodb_provisioned_peak_sized_upper_bound": ddb["provisioned_peak_sized_upper_bound"]["total"],
            "mongodb_atlas_m30": mongo["total"],
            "cassandra_self_hosted_3xi4i_xlarge": cass["total"],
        })
    return points


def find_crossover(points, column, baseline):
    previous = None
    for point in points:
        difference = point[column] - baseline
        if difference == 0:
            return point["writes_per_month"]
        if difference > 0:
            if previous is None:
                return point["writes_per_month"]
            previous_difference = previous[column] - baseline
            fraction = -previous_difference / (difference - previous_difference)
            span = point["writes_per_month"] - previous["writes_per_month"]
            return round(previous["writes_per_month"] + span * fraction)
        previous = point
    return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--envelope", default=str(ROOT / "workload-envelope.example.yml"))
    parser.add_argument("--prices", default=str(ROOT / "cost-model" / "prices.json"))
    parser.add_argument("--output", default=str(ROOT / "results" / "cost-report.json"))
    args = parser.parse_args()

    envelope = yaml.safe_load(Path(args.envelope).read_text(encoding="utf-8"))
    prices = load_json(Path(args.prices))
    ddb = dynamodb_costs(envelope, prices)
    mongo = mongodb_costs(envelope, prices)
    cass = cassandra_costs(envelope, prices)
    points = sweep(envelope, prices)

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "currency": prices["currency"],
        "region": prices["region"],
        "price_snapshot_date": prices["retrieved_at"],
        "workload": envelope["workload_name"],
        "assumptions": {
            "hours_per_month": HOURS_PER_MONTH,
            "dynamodb_free_tier_applied": False,
            "labor_included": False,
            "taxes_included": False,
            "network_egress_included": False,
        },
        "input_envelope": envelope,
        "dynamodb": ddb,
        "mongodb_atlas": mongo,
        "cassandra_self_hosted": cass,
        "write_volume_sweep": points,
        "crossovers": {
            "dynamodb_on_demand_reaches_mongodb_atlas_at_writes": find_crossover(points, "dynamodb_on_demand", mongo["total"]),
            "dynamodb_on_demand_reaches_cassandra_at_writes": find_crossover(points, "dynamodb_on_demand", cass["total"]),
            "dynamodb_provisioned_average_reaches_mongodb_atlas_at_writes": find_crossover(
                points, "dynamodb_provisioned_average_plus_20pct", mongo["total"]
            ),
            "dynamodb_provisioned_average_reaches_cassandra_at_writes": find_crossover(
                points, "dynamodb_provisioned_average_plus_20pct", cass["total"]
            ),
        },
        "price_sources": {
            "dynamodb": prices["dynamodb"]["source"],
            "mongodb_atlas": prices["mongodb_atlas"]["source"],
            "cassandra_self_hosted_ec2": prices["cassandra_self_hosted_ec2"]["source"],
        },
    }

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {output}")
    print(json.dumps({
        "dynamodb_on_demand": ddb["on_demand"]["total"],
        "dynamodb_provisioned_average_plus_20pct": ddb["provisioned_average_plus_20pct"]["total"],
        "dynamodb_provisioned_peak_upper_bound": ddb["provisioned_peak_sized_upper_bound"]["total"],
        "mongodb_atlas": mongo["total"],
        "cassandra_self_hosted": cass["total"],
        "crossover_mongo_writes": report["crossovers"]["dynamodb_on_demand_reaches_mongodb_atlas_at_writes"],
        "crossover_cassandra_writes": report["crossovers"]["dynamodb_on_demand_reaches_cassandra_at_writes"],
    }, indent=2))


if __name__ == "__main__":
    main()
