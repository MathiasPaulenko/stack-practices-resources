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


def main() -> int:
    baseline_text = BASELINE_PATH.read_text(encoding="utf-8")
    baseline = json.loads(baseline_text)
    cases = baseline["cases"]

    hash_only = [
        {"id": case["id"], "input": case["input"], "sha256": hashlib.sha256(case["output"].encode("utf-8")).hexdigest()}
        for case in cases
    ]
    scrubbed = [
        {"id": case["id"], "input": case["input"], "output": scrub_metadata(case["output"])}
        for case in cases
    ]
    business = [
        {"id": case["id"], "input": case["input"], "projection": business_projection(case["output"])}
        for case in cases
    ]
    business_hashes = [
        {"id": case["id"], "input": case["input"], "sha256": business_hash(case["output"])}
        for case in cases
    ]

    sizes = {
        "fullOutputBytes": len(baseline_text.encode("utf-8")),
        "hashOnlyBytes": encoded_size(hash_only),
        "scrubbedOutputBytes": encoded_size(scrubbed),
        "businessProjectionBytes": encoded_size(business),
        "businessHashBytes": encoded_size(business_hashes),
    }
    payload = {
        "methodology": {
            "measuredAt": "2026-12-29",
            "caseCount": len(cases),
            "note": "Sizes are UTF-8 JSON payloads with the same inputs and indentation; only the oracle representation changes.",
        },
        **sizes,
        "hashVsFullReductionPct": round((1 - sizes["hashOnlyBytes"] / sizes["fullOutputBytes"]) * 100, 2),
        "businessVsFullReductionPct": round((1 - sizes["businessProjectionBytes"] / sizes["fullOutputBytes"]) * 100, 2),
        "businessHashVsFullReductionPct": round((1 - sizes["businessHashBytes"] / sizes["fullOutputBytes"]) * 100, 2),
        "sha256": hashlib.sha256(json.dumps(sizes, sort_keys=True).encode("utf-8")).hexdigest(),
    }
    OUTPUT_PATH.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(sizes, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
