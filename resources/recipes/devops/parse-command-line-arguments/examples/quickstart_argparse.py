#!/usr/bin/env python3
"""Minimal argparse CLI with typed options and subcommands."""

import argparse


def positive_int(value: str) -> int:
    try:
        parsed = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"invalid positive integer: {value!r}") from exc
    if parsed < 1:
        raise argparse.ArgumentTypeError(f"invalid positive integer: {value!r}")
    return parsed


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="filex", description="Transform text files.")
    parser.add_argument("--version", action="version", version="filex 1.0.0")
    subcommands = parser.add_subparsers(dest="command", required=True)

    convert = subcommands.add_parser("convert", help="copy text with transformations")
    convert.add_argument("input", metavar="INPUT", help="input file, or '-' for stdin")
    convert.add_argument("-o", "--output", metavar="PATH", default="-", help="output file")
    convert.add_argument("--count", metavar="N", type=positive_int, default=1)
    convert.add_argument("--uppercase", action="store_true")
    convert.add_argument("--verbose", action="store_true")

    validate = subcommands.add_parser("validate", help="check text shape")
    validate.add_argument("input", metavar="INPUT", help="input file, or '-' for stdin")
    validate.add_argument("--strict", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "convert":
        print(
            "command=convert "
            f"input={args.input} output={args.output} count={args.count} "
            f"uppercase={str(args.uppercase).lower()} verbose={str(args.verbose).lower()}"
        )
    else:
        print(
            f"command=validate input={args.input} "
            f"strict={str(args.strict).lower()}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
