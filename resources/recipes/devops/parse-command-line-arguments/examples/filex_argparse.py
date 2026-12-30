#!/usr/bin/env python3
"""A small file utility used to demonstrate argparse in a production-shaped CLI."""

import argparse
import sys
from pathlib import Path


def positive_int(value: str) -> int:
    try:
        parsed = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"invalid positive integer: {value!r}") from exc
    if parsed < 1:
        raise argparse.ArgumentTypeError(f"invalid positive integer: {value!r}")
    return parsed


def read_input(source: str) -> str:
    if source == "-":
        return sys.stdin.read()
    try:
        return Path(source).read_text(encoding="utf-8")
    except OSError as exc:
        detail = exc.strerror or str(exc)
        raise RuntimeError(f"cannot read {source}: {detail}") from exc


def write_output(target: str, text: str) -> int:
    data = text.encode("utf-8")
    if target == "-":
        sys.stdout.buffer.write(data)
        return len(data)
    try:
        Path(target).write_text(text, encoding="utf-8")
    except OSError as exc:
        detail = exc.strerror or str(exc)
        raise RuntimeError(f"cannot write {target}: {detail}") from exc
    return len(data)


def convert(args: argparse.Namespace) -> int:
    try:
        text = read_input(args.input)
    except RuntimeError as exc:
        print(f"filex: error: {exc}", file=sys.stderr)
        return 3

    if args.uppercase:
        text = text.upper()
    rendered = text * args.count

    try:
        byte_count = write_output(args.output, rendered)
    except RuntimeError as exc:
        print(f"filex: error: {exc}", file=sys.stderr)
        return 3

    if args.verbose:
        print(
            f"read={args.input} write={args.output} bytes={byte_count}",
            file=sys.stderr,
        )
    return 0


def validate(args: argparse.Namespace) -> int:
    try:
        text = read_input(args.input)
    except RuntimeError as exc:
        print(f"filex: error: {exc}", file=sys.stderr)
        return 3

    lines = text.splitlines()
    if not text.strip():
        print("filex: error: input is empty", file=sys.stderr)
        return 3
    if args.strict and any(line != line.rstrip() for line in lines):
        print("filex: error: trailing whitespace in strict mode", file=sys.stderr)
        return 3

    print(f"valid=true lines={len(lines)}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="filex",
        description="Transform and validate UTF-8 text files.",
    )
    parser.add_argument("--version", action="version", version="filex 1.0.0")
    subcommands = parser.add_subparsers(dest="command", required=True)

    convert_parser = subcommands.add_parser(
        "convert", help="copy text while applying simple transformations"
    )
    convert_parser.add_argument("input", metavar="INPUT", help="input file, or '-' for stdin")
    convert_parser.add_argument(
        "-o", "--output", metavar="PATH", default="-", help="output file, or '-' for stdout"
    )
    convert_parser.add_argument(
        "--count", metavar="N", type=positive_int, default=1, help="repeat the input N times"
    )
    convert_parser.add_argument("--uppercase", action="store_true", help="uppercase the text")
    convert_parser.add_argument(
        "--verbose", action="store_true", help="write diagnostics to stderr"
    )
    convert_parser.set_defaults(handler=convert)

    validate_parser = subcommands.add_parser("validate", help="check text shape")
    validate_parser.add_argument("input", metavar="INPUT", help="input file, or '-' for stdin")
    validate_parser.add_argument(
        "--strict", action="store_true", help="reject trailing whitespace"
    )
    validate_parser.set_defaults(handler=validate)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.handler(args)


if __name__ == "__main__":
    raise SystemExit(main())
