"""Run the complete pytest production laboratory."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from suite_lab.benchmark import run_benchmark
from suite_lab.cache_demo import run_cache_demo
from suite_lab.collision_demo import run_collision_demos
from suite_lab.render_figures import render_all

ROOT = Path(__file__).resolve().parent


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repetitions", type=int, default=3)
    parser.add_argument("--hyperfine", action="store_true", help="also refresh the hyperfine validation artifact")
    parser.add_argument("--hyperfine-runs", type=int, default=10, help="measured runs per hyperfine command")
    args = parser.parse_args()

    benchmark = run_benchmark(ROOT, repetitions=args.repetitions)
    collisions = run_collision_demos(ROOT)
    cache = run_cache_demo(ROOT)
    figures = render_all(ROOT / "data", ROOT / "figures")
    hyperfine = None
    if args.hyperfine:
        from scripts.run_hyperfine_validation import run_validation

        hyperfine = str(run_validation(ROOT, runs=args.hyperfine_runs).relative_to(ROOT))
    print(
        json.dumps(
            {
                "benchmark": benchmark,
                "collision_returncodes": {key: value["returncode"] for key, value in collisions.items()},
                "cache": cache,
                "figures": len(figures),
                "hyperfine": hyperfine,
            },
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
