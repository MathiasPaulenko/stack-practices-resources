"""Generate or verify the deterministic invoice corpus used by the lab."""

import argparse
import hashlib
import json
import random
from pathlib import Path

SEED = 20261229
MEASURED_AT = "2026-12-29"
CORPUS_PATH = Path(__file__).with_name("corpus.json")


def invoice(customer_type: str, region: str, subtotal: float, tax_exempt: bool = False) -> dict:
    return {
        "customer_type": customer_type,
        "region": region,
        "subtotal": subtotal,
        "tax_exempt": tax_exempt,
    }


def random_cases(count: int) -> list[dict]:
    rng = random.Random(SEED)
    cases = []
    types = ["standard", "premium", "vip"]
    regions = ["us", "eu", "latam"]
    for index in range(count):
        cases.append(
            {
                "id": f"random-{index + 1:03d}",
                "stratum": "random",
                "input": invoice(
                    rng.choice(types),
                    rng.choice(regions),
                    round(rng.uniform(0, 1500), 2),
                    rng.random() < 0.18,
                ),
            }
        )
    return cases


def boundary_cases() -> list[dict]:
    cases = []

    rounding_inputs = [100.10, 200.30, 40.10, 60.30, 80.50, 120.70]
    for index, subtotal in enumerate(rounding_inputs):
        for customer_type in ("premium", "vip"):
            cases.append(
                {
                    "id": f"rounding-{len(cases) + 1:03d}",
                    "stratum": "rounding",
                    "input": invoice(customer_type, "eu", subtotal, index % 3 == 0),
                }
            )

    threshold_inputs = [890.0, 900.0, 920.0, 950.0, 980.0, 1000.0, 1010.0]
    for subtotal in threshold_inputs:
        for customer_type in ("standard", "premium"):
            cases.append(
                {
                    "id": f"threshold-{len(cases) + 1:03d}",
                    "stratum": "status-threshold",
                    "input": invoice(customer_type, "us", subtotal),
                }
            )

    high_vip_inputs = [500.0, 750.0, 1200.0]
    for subtotal in high_vip_inputs:
        for region in ("us", "eu", "latam"):
            cases.append(
                {
                    "id": f"vip-cap-{len(cases) + 1:03d}",
                    "stratum": "vip-discount-cap",
                    "input": invoice("vip", region, subtotal, region == "latam"),
                }
            )

    edge_inputs = [
        ("edge-zero", invoice("standard", "us", 0.0)),
        ("edge-negative", invoice("standard", "us", -1.0)),
        ("edge-unknown-customer", invoice("enterprise", "us", 100.0)),
        ("edge-unknown-region", invoice("standard", "apac", 100.0)),
        ("edge-cent-half-up", invoice("standard", "us", 0.005)),
        ("edge-cent-half-down", invoice("standard", "us", 0.004)),
    ]
    for case_id, input_data in edge_inputs:
        cases.append({"id": case_id, "stratum": "edge", "input": input_data})

    while len(cases) < 60:
        index = len(cases) + 1
        cases.append(
            {
                "id": f"boundary-{index:03d}",
                "stratum": "boundary-fill",
                "input": invoice("vip" if index % 2 else "premium", "latam", 500 + index * 3.17, index % 4 == 0),
            }
        )

    if len(cases) != 60:
        raise ValueError(f"boundary corpus must contain 60 cases, got {len(cases)}")
    return cases


def corpus_payload() -> dict:
    cases = random_cases(180) + boundary_cases()
    return {
        "methodology": {
            "seed": SEED,
            "measuredAt": MEASURED_AT,
            "caseCount": len(cases),
            "strata": "180 seeded random cases plus 60 boundary cases aimed at rounding, status, cap, and validation branches",
        },
        "cases": cases,
    }


def canonical_json(payload: dict) -> str:
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"


def payload_hash(payload: dict) -> str:
    return hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="verify that corpus.json is reproducible")
    args = parser.parse_args()

    payload = corpus_payload()
    rendered = canonical_json(payload)
    if args.check:
        existing = CORPUS_PATH.read_text(encoding="utf-8")
        if existing != rendered:
            print("corpus.json is not reproducible from the fixed seed")
            return 1
        print(f"corpus reproducible: sha256 {payload_hash(payload)}")
        return 0

    CORPUS_PATH.write_text(rendered, encoding="utf-8")
    print(f"wrote {len(payload['cases'])} cases, sha256 {payload_hash(payload)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
