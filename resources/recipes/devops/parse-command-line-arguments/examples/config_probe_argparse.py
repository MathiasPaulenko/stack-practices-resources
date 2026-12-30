#!/usr/bin/env python3
"""Resolve one CLI setting through flag, environment, config file, and default."""

import argparse
import os
from pathlib import Path

DEFAULT_OUTPUT = "-"


def read_properties(path: str | None) -> dict[str, str]:
    if path is None:
        return {}
    config_path = Path(path)
    if not config_path.exists():
        return {}

    values = {}
    for raw_line in config_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        key, separator, value = line.partition("=")
        if separator:
            values[key.strip()] = value.strip()
    return values


def resolve_output(cli_output: str | None, config_path: str | None) -> tuple[str, str]:
    if cli_output is not None:
        return cli_output, "cli"

    env_output = os.environ.get("FILEX_OUTPUT")
    if env_output:
        return env_output, "env"

    config_output = read_properties(config_path).get("output")
    if config_output:
        return config_output, "config"

    return DEFAULT_OUTPUT, "default"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="config-probe")
    parser.add_argument("--output", metavar="PATH", help="explicit output path")
    parser.add_argument("--config", metavar="PATH", help="properties file")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    output, source = resolve_output(args.output, args.config)
    print(f"output={output} source={source}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
