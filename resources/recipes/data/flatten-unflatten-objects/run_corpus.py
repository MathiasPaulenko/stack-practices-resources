"""Run the shared conformance corpus with the Python implementations."""

from __future__ import annotations

import copy
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import flatten_dict

from flatten import flatten as reference_flatten
from flatten import unflatten as reference_unflatten

BASE_DIR = Path(__file__).parent


def materialize(case: dict[str, Any]) -> Any:
    spec = case.get("input_spec")
    if not spec:
        return copy.deepcopy(case.get("input"))

    if spec["kind"] == "chain":
        value: Any = spec["leaf"]
        for level in range(spec["depth"], 0, -1):
            value = {f"level{level}": value}
        return value

    if spec["kind"] == "circular":
        value = {"name": "cycle"}
        value["self"] = value
        return value

    raise ValueError(f"unknown input spec: {spec['kind']}")


def error_result(error: BaseException) -> dict[str, Any]:
    return {
        "outcome": "error",
        "match": None,
        "detail": f"{type(error).__name__}: {str(error)[:140]}",
    }


def evaluate_round_trip(
    flatten_func: Callable[[Any], Any],
    unflatten_func: Callable[[Any], Any],
    source: Any,
) -> dict[str, Any]:
    try:
        flattened = flatten_func(source)
        restored = unflatten_func(flattened)
    except BaseException as error:  # includes RecursionError for circular inputs
        return error_result(error)

    outcome = "lossless" if restored == source else "changed"
    result: dict[str, Any] = {"outcome": outcome, "match": None}
    if outcome == "changed":
        result["detail"] = "round-trip completed but the structure changed"
    return result


def evaluate_unflatten(unflatten_func: Callable[[Any], Any], flat_input: dict[str, Any]) -> dict[str, Any]:
    try:
        unflatten_func(copy.deepcopy(flat_input))
    except BaseException as error:
        return error_result(error)
    return {"outcome": "accepted", "match": None, "detail": "invalid input was accepted without an error"}


def flatten_dict_flatten(value: Any) -> Any:
    return flatten_dict.flatten(
        value,
        reducer="dot",
        enumerate_types=(list,),
        keep_empty_types=(dict, list),
    )


def flatten_dict_unflatten(value: Any) -> Any:
    return flatten_dict.unflatten(value, splitter="dot")


def run() -> dict[str, Any]:
    corpus = json.loads((BASE_DIR / "conformance-corpus.json").read_text(encoding="utf-8"))
    implementations = {
        "python_reference": (reference_flatten, reference_unflatten),
        "flatten_dict": (flatten_dict_flatten, flatten_dict_unflatten),
    }

    cases = []
    for case in corpus["cases"]:
        results = {}
        for name, (flatten_func, unflatten_func) in implementations.items():
            if case["operation"] == "round_trip":
                result = evaluate_round_trip(flatten_func, unflatten_func, materialize(case))
            else:
                result = evaluate_unflatten(unflatten_func, case["flat_input"])
            result["match"] = result["outcome"] == case["expected"]
            results[name] = result

        cases.append({
            "id": case["id"],
            "operation": case["operation"],
            "expected": case["expected"],
            "results": results,
        })

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "runtime": {
            "python": sys.version.split()[0],
            "flatten-dict": flatten_dict.__version__,
        },
        "cases": cases,
    }


if __name__ == "__main__":
    output = run()
    output_path = BASE_DIR / "results-python.json"
    output_path.write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    total = len(output["cases"]) * len(output["cases"][0]["results"])
    matches = sum(
        1
        for case in output["cases"]
        for result in case["results"].values()
        if result["match"]
    )
    print(f"python corpus: {matches}/{total} implementation results match the contract")
    print(f"wrote {output_path.name}")
