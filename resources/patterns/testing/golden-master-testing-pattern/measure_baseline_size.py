"""Measure the storage trade-off of full-output, hash-only, and business-projection baselines."""

import hashlib
import json
from pathlib import Path

from oracle import business_hash, business_projection, scrub_metadata

ROOT = Path(__file__).parent
BASELINE_PATH = ROOT / "golden_master.json"
OUTPUT_PATH = ROOT / "outputs" / "baseline-size.json"


def encoded_size(payload: object) -> int:
    return len((json.dumps(payload, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))


def measured_payload(cases: list[dict], representation_key: str, value_for_case) -> dict:
    rows = []
    for case in cases:
        row = {"id": case["id"], "stratum": case["stratum"], "input": case["input"]}
        row[representation_key] = value_for_case(case)
        rows.append(row)
    return {
        "methodology": {
            "measuredAt": "2026-12-29",
            "caseCount": len(cases),
            "note": "Same case metadata and indentation; only the oracle representation changes.",
        },
        "cases": rows,
    }


def main() -> int:
    baseline = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    cases = baseline["cases"]

    full = measured_payload(cases, "output", lambda case: case["output"])
    hash_only = measured_payload(
        cases,
        "sha256",
        lambda case: hashlib.sha256(case["output"].encode("utf-8")).hexdigest(),
    )
    scrubbed = measured_payload(cases, "output", lambda case: scrub_metadata(case["output"]))
    business = measured_payload(cases, "projection", lambda case: business_projection(case["output"]))
    business_hashes = measured_payload(cases, "sha256", lambda case: business_hash(case["output"]))

    sizes = {
        "fullOutputBytes": encoded_size(full),
        "hashOnlyBytes": encoded_size(hash_only),
        "scrubbedOutputBytes": encoded_size(scrubbed),
        "businessProjectionBytes": encoded_size(business),
        "businessHashBytes": encoded_size(business_hashes),
    }
    payload = {
        "methodology": {
            "measuredAt": "2026-12-29",
            "caseCount": len(cases),
            "note": "Sizes are UTF-8 JSON payloads with identical case metadata and indentation; only the oracle representation changes.",
        },
        **sizes,
        "hashVsFullReductionPct": round((1 - sizes["hashOnlyBytes"] / sizes["fullOutputBytes"]) * 100, 2),
        "scrubbedVsFullReductionPct": round((1 - sizes["scrubbedOutputBytes"] / sizes["fullOutputBytes"]) * 100, 2),
        "businessVsFullReductionPct": round((1 - sizes["businessProjectionBytes"] / sizes["fullOutputBytes"]) * 100, 2),
        "businessHashVsFullReductionPct": round((1 - sizes["businessHashBytes"] / sizes["fullOutputBytes"]) * 100, 2),
        "sha256": hashlib.sha256(json.dumps(sizes, sort_keys=True).encode("utf-8")).hexdigest(),
    }
    OUTPUT_PATH.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(sizes, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
