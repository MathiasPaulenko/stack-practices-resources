"""Reproduce the event-sourcing + CQRS laboratory measurements."""
from __future__ import annotations

import argparse
from pathlib import Path

from lab.measure import run_all
from lab.render_figures import render_all


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--quick", action="store_true", help="run a reduced smoke matrix")
    parser.add_argument("--skip-figures", action="store_true", help="only refresh measurement datasets")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    run_all(root, quick=args.quick)
    if not args.skip_figures:
        render_all(root)


if __name__ == "__main__":
    main()
