"""Create compact text excerpts from the measured lab outputs."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUTPUTS = ROOT / "outputs"


def load(name: str) -> dict:
    return json.loads((OUTPUTS / name).read_text(encoding="utf-8"))


def write(name: str, text: str) -> None:
    (OUTPUTS / name).write_text(text.rstrip() + "\n", encoding="utf-8")


def main() -> None:
    methodology = load("methodology.json")
    esr = load("esr-explain.json")
    covered = load("covered-query.json")
    partial = load("partial-index.json")
    multikey = load("multikey-index.json")
    hidden = load("hide-index.json")
    write_cost = load("write-cost.json")

    esr_lines = [
        f"MongoDB {methodology['mongoServerVersion']} · measured {methodology['measuredAt']} · 80,000 orders",
        "configuration                 stage path                    keys      docs      returned",
        "---------------------------   ---------------------------   -------   -------   --------",
    ]
    labels = {
        "no_index": "no index",
        "wrong_order": "status,total,createdAt",
        "esr": "status,createdAt,total",
    }
    for key in ["no_index", "wrong_order", "esr"]:
        row = esr["configurations"][key]
        stats = row["executionStats"]
        esr_lines.append(
            f"{labels[key]:<27}   {row['stagePath']:<27}   "
            f"{stats['totalKeysExamined']:<7}   {stats['totalDocsExamined']:<7}   {stats['nReturned']:<8}"
        )
    write("esr-summary.txt", "\n".join(esr_lines))

    covered_lines = [
        f"MongoDB {methodology['mongoServerVersion']} · covered query experiment · measured {methodology['measuredAt']}",
        "projection                    stage path                         docs examined",
        "---------------------------   --------------------------------   -------------",
        (
            f"email,lastLogin,_id:0         {covered['withoutId']['stagePath']:<32}   "
            f"{covered['withoutId']['executionStats']['totalDocsExamined']}"
        ),
        (
            f"email,lastLogin,_id:1         {covered['withId']['stagePath']:<32}   "
            f"{covered['withId']['executionStats']['totalDocsExamined']}"
        ),
    ]
    partial_lines = [
        f"MongoDB {methodology['mongoServerVersion']} · partial index experiment · measured {methodology['measuredAt']}",
        f"status+email guaranteed       {partial['guaranteed']['stagePath']}",
        f"email only, no guarantee      {partial['notGuaranteed']['stagePath']}",
    ]
    write("covered-summary.txt", "\n".join(covered_lines))
    write("partial-summary.txt", "\n".join(partial_lines))
    write("covered-partial-summary.txt", "\n".join(covered_lines + [""] + ["partial index"] + partial_lines[1:]))

    error = multikey["compoundViolation"]
    operational_lines = [
        f"MongoDB {methodology['mongoServerVersion']} · operational checks · measured {methodology['measuredAt']}",
        "multikey array index",
        f"tags query                    {multikey['singleArrayIndex']['stagePath']}",
        f"isMultikey                    {str(multikey['singleArrayIndex']['isMultikey']).lower()}",
        "",
        "compound multikey violation",
        f"error code                    {error['errorCode']}",
        f"error                         {error['errmsg'].splitlines()[0]}",
        "",
        "hidden index rehearsal",
        f"before hide                   {hidden['beforeHide']['stagePath']}",
        f"while hidden                  {hidden['whileHidden']['stagePath']}",
        f"after unhide                  {hidden['afterUnhide']['stagePath']}",
    ]
    write("operational-summary.txt", "\n".join(operational_lines))

    write_lines = [
        f"MongoDB {methodology['mongoServerVersion']} · write benchmark · measured {methodology['measuredAt']}",
        "secondary indexes   insert ops/s   update ops/s   index size MB",
        "-----------------   ------------   ------------   -------------",
    ]
    for row in write_cost["configurations"]:
        size_mb = row["totalIndexSizeBytes"] / (1024 * 1024)
        write_lines.append(
            f"{row['indexCount']:<17}   {row['insert']['operationsPerSecond']:<12.2f}   "
            f"{row['update']['operationsPerSecond']:<12.2f}   {size_mb:.2f}"
        )
    write_lines.extend(
        [
            "",
            f"Scope: local Docker, bulk writes, median of {write_cost['roundsPerConfiguration']} rounds. Use for shape and comparison, not production capacity planning.",
            "Note: indexed-field updates are the stronger signal; insert timings are directional because low-index neighbors are noise-sensitive in this harness.",
        ]
    )
    write("write-cost-summary.txt", "\n".join(write_lines))

    ttl = load("ttl-deletion.json")
    stats = ttl["stats"]
    ttl_lines = [
        f"MongoDB {ttl['mongoServerVersion']} · TTL deletion experiment · measured {ttl['measuredAt']}",
        f"{stats['insertedCount']} documents in {len(ttl['groups'])} groups, expireAt staggered 4s apart, expireAfterSeconds: 0",
        "",
        "group   expires at (relative)   deletion lag after expiry",
        "-----   ---------------------   --------------------------",
    ]
    for group in ttl["groups"]:
        offset = group["group"] * 4
        relative = f"+{offset}s"
        ttl_lines.append(f"{group['group']:<7} {relative:<23} {group['lagSeconds']}s")
    ttl_lines.extend(
        [
            "",
            f"inserted {stats['insertedCount']}, deleted {stats['deletedCount']} within a {stats['capSeconds']}s cap",
            f"median lag {stats['lagMedianSeconds']}s · min {stats['lagMinSeconds']}s · max {stats['lagMaxSeconds']}s",
            "",
            "No document vanished at its expireAt. Every deletion waited for a sweeper pass:",
            "TTL deletion is asynchronous and the lag is tens of seconds, so a TTL index",
            "is not a precise deletion deadline.",
        ]
    )
    write("ttl-summary.txt", "\n".join(ttl_lines))

    anatomy = load("index-size-anatomy.json")
    scaling = anatomy["multikeyScaling"]
    comparison = anatomy["wildcardVsTargeted"]
    size_lines = [
        f"MongoDB {anatomy['mongoServerVersion']} · index size anatomy · measured {anatomy['measuredAt']}",
        "collStats index sizes on WiredTiger; absolute bytes depend on compression,",
        "the comparison across shapes sharing corpus and server is the signal.",
        "",
        "multikey scaling: same documents, same tag pool, only array length differs",
        "array length   documents   index size bytes   bytes per document",
        "------------   ---------   ----------------   ------------------",
    ]
    for entry in scaling["collections"]:
        size_lines.append(
            f"{entry['arrayLength']:<12}   {entry['documents']:<9}   "
            f"{entry['indexSizeBytes']:<16}   {entry['bytesPerDocument']}"
        )
    wildcard = comparison["wildcardIndex"]
    targeted = comparison["targetedCompoundIndex"]
    size_lines.extend(
        [
            "",
            f"wildcard vs targeted compound: same {comparison['documents']} documents, "
            f"{comparison['attributeKeysPerDocument']} attribute keys per document",
            f"wildcard attrs.$**       {wildcard['sizeBytes']} bytes ({wildcard['bytesPerDocument']} per doc)",
            f"compound color+size      {targeted['sizeBytes']} bytes ({targeted['bytesPerDocument']} per doc)",
            "",
            "Array elements multiply index entries, and the wildcard index pays for every",
            "attribute the schema carries, not just the two the queries use.",
        ]
    )
    write("index-size-summary.txt", "\n".join(size_lines))

    print("wrote text summaries")


if __name__ == "__main__":
    main()
