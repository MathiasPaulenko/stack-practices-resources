"""Validate a JSON document against a JSON Schema with the jsonschema library.

Usage:
    pip install -r requirements.txt
    python validate_jsonschema.py [document.json] [schema.json]
"""

import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker
from jsonschema.exceptions import ValidationError

DATA_DIR = Path(__file__).parent / "data"


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    document_path = Path(sys.argv[1]) if len(sys.argv) > 1 else DATA_DIR / "user_valid.json"
    schema_path = Path(sys.argv[2]) if len(sys.argv) > 2 else DATA_DIR / "user_schema.json"

    schema = load_json(schema_path)
    document = load_json(document_path)

    # FormatChecker makes "format": "email" and friends actually enforced.
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    errors = sorted(validator.iter_errors(document), key=lambda e: list(e.absolute_path))

    if not errors:
        print(f"{document_path.name}: valid")
        return 0

    print(f"{document_path.name}: {len(errors)} error(s)")
    for error in errors:
        path = ".".join(str(p) for p in error.absolute_path) or "<root>"
        print(f"  - {path}: {error.message}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
