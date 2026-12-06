"""Reference implementation for the typed-bracket path contract."""

from __future__ import annotations

import copy
import json
import math
import re
from typing import Any, Literal

Segment = tuple[Literal["key"], str] | tuple[Literal["index"], int]

_SAFE_KEY = re.compile(r"^[A-Za-z_][A-Za-z0-9_-]*$")
_MISSING = object()


class PathContractError(ValueError):
    """Base error for paths or values outside the contract."""


class DepthLimitError(PathContractError):
    """Raised when nesting exceeds the configured depth limit."""


class CircularReferenceError(PathContractError):
    """Raised when flattening a cyclic object graph."""


class PathConflictError(PathContractError):
    """Raised when two flat paths cannot coexist in one structure."""


def _is_json_scalar(value: Any) -> bool:
    if value is None or isinstance(value, (str, bool, int)):
        return True
    return isinstance(value, float) and math.isfinite(value)


def _quoted_key(key: str) -> str:
    return "[" + json.dumps(key, ensure_ascii=False) + "]"


def render_path(segments: list[Segment]) -> str:
    """Render typed path segments using the typed-bracket notation."""
    if not segments:
        raise PathContractError("cannot render an empty path")

    rendered = ""
    for kind, value in segments:
        if kind == "index":
            rendered += f"[{value}]"
            continue

        key = str(value)
        if _SAFE_KEY.fullmatch(key):
            rendered += key if not rendered else "." + key
        else:
            rendered += _quoted_key(key)
    return rendered


def parse_path(path: str) -> list[Segment]:
    """Parse a typed-bracket path into object-key and array-index segments."""
    if not isinstance(path, str) or not path:
        raise PathContractError("path must be a non-empty string")

    decoder = json.JSONDecoder()
    segments: list[Segment] = []
    index = 0
    allow_bare_key = True

    while index < len(path):
        char = path[index]

        if char == ".":
            if allow_bare_key:
                raise PathContractError(f"unexpected dot in path {path!r}")
            allow_bare_key = True
            index += 1
            if index >= len(path):
                raise PathContractError(f"path cannot end with a dot: {path!r}")
            continue

        if char == "[":
            if index + 1 < len(path) and path[index + 1] == '"':
                try:
                    key, end = decoder.raw_decode(path, index + 1)
                except json.JSONDecodeError as exc:
                    raise PathContractError(f"invalid quoted key in path {path!r}") from exc
                if not isinstance(key, str) or end >= len(path) or path[end] != "]":
                    raise PathContractError(f"unclosed quoted key in path {path!r}")
                segments.append(("key", key))
                index = end + 1
            else:
                end = index + 1
                while end < len(path) and path[end].isdigit():
                    end += 1
                digits = path[index + 1:end]
                if not digits or end >= len(path) or path[end] != "]":
                    raise PathContractError(f"invalid array index in path {path!r}")
                if len(digits) > 1 and digits.startswith("0"):
                    raise PathContractError(f"array index cannot have leading zeros in path {path!r}")
                segments.append(("index", int(digits)))
                index = end + 1
            allow_bare_key = False
            continue

        if not allow_bare_key:
            raise PathContractError(f"missing dot before object key in path {path!r}")

        end = index
        while end < len(path) and path[end] not in ".[":
            end += 1
        key = path[index:end]
        if not _SAFE_KEY.fullmatch(key):
            raise PathContractError(f"object key must be quoted in path {path!r}: {key!r}")
        segments.append(("key", key))
        index = end
        allow_bare_key = False

    if allow_bare_key:
        raise PathContractError(f"path cannot end with a dot: {path!r}")
    return segments


def flatten(obj: Any, *, max_depth: int = 32, preserve_empty: bool = True) -> dict[str, Any]:
    """Flatten a JSON-compatible object or array into typed-bracket paths."""
    if not isinstance(obj, (dict, list)):
        raise PathContractError("root value must be an object or an array")
    if not obj:
        raise PathContractError("empty root containers cannot be represented without metadata")

    result: dict[str, Any] = {}
    active_containers: set[int] = set()

    def walk(value: Any, segments: list[Segment]) -> None:
        if len(segments) > max_depth:
            raise DepthLimitError(f"path depth exceeds {max_depth}")

        if isinstance(value, (dict, list)):
            if id(value) in active_containers:
                raise CircularReferenceError("circular reference detected")
            if not value:
                if not preserve_empty:
                    return
                if not segments:
                    raise PathContractError("empty root containers cannot be represented without metadata")
                result[render_path(segments)] = copy.deepcopy(value)
                return

            active_containers.add(id(value))
            try:
                if isinstance(value, dict):
                    for key, child in value.items():
                        if not isinstance(key, str):
                            raise PathContractError("object keys must be strings")
                        walk(child, [*segments, ("key", key)])
                else:
                    for child_index, child in enumerate(value):
                        walk(child, [*segments, ("index", child_index)])
            finally:
                active_containers.remove(id(value))
            return

        if not _is_json_scalar(value):
            raise PathContractError(f"non-JSON leaf type: {type(value).__name__}")
        if not segments:
            raise PathContractError("scalar root values cannot be represented as paths")
        result[render_path(segments)] = value

    walk(obj, [])
    return result


def _container_for(segment: Segment) -> dict[str, Any] | list[Any]:
    return [] if segment[0] == "index" else {}


def _validate_flat_value(value: Any) -> None:
    if _is_json_scalar(value):
        return
    if isinstance(value, (dict, list)) and not value:
        return
    raise PathContractError("flat values must be JSON scalars or empty containers")


def _assert_no_missing_slots(value: Any) -> None:
    if isinstance(value, list):
        for item in value:
            if item is _MISSING:
                raise PathConflictError("array paths cannot skip indexes")
            _assert_no_missing_slots(item)
    elif isinstance(value, dict):
        for item in value.values():
            _assert_no_missing_slots(item)


def _set_path(root: Any, segments: list[Segment], value: Any) -> None:
    node = root
    for position, segment in enumerate(segments):
        is_last = position == len(segments) - 1
        kind, raw = segment

        if kind == "key":
            key = str(raw)
            if not isinstance(node, dict):
                raise PathConflictError("object key conflicts with an array or scalar path")
            if is_last:
                if key in node:
                    raise PathConflictError(f"duplicate or conflicting path at {key!r}")
                node[key] = copy.deepcopy(value)
                return

            next_segment = segments[position + 1]
            if key not in node:
                node[key] = _container_for(next_segment)
            expected_type = list if next_segment[0] == "index" else dict
            if not isinstance(node[key], expected_type):
                raise PathConflictError(f"path conflict at object key {key!r}")
            node = node[key]
            continue

        array_index = int(raw)
        if not isinstance(node, list):
            raise PathConflictError("array index conflicts with an object or scalar path")
        while len(node) <= array_index:
            node.append(_MISSING)

        if is_last:
            if node[array_index] is not _MISSING:
                raise PathConflictError(f"duplicate or conflicting path at index {array_index}")
            node[array_index] = copy.deepcopy(value)
            return

        next_segment = segments[position + 1]
        if node[array_index] is _MISSING:
            node[array_index] = _container_for(next_segment)
        expected_type = list if next_segment[0] == "index" else dict
        if not isinstance(node[array_index], expected_type):
            raise PathConflictError(f"path conflict at array index {array_index}")
        node = node[array_index]


def unflatten(flat: dict[str, Any], *, max_depth: int = 32) -> Any:
    """Rebuild a JSON-compatible structure from typed-bracket paths."""
    if not isinstance(flat, dict) or not flat:
        raise PathContractError("flat input must be a non-empty object")

    root: Any = None
    for path, value in flat.items():
        segments = parse_path(path)
        if len(segments) > max_depth:
            raise DepthLimitError(f"path depth exceeds {max_depth}")
        _validate_flat_value(value)

        if root is None:
            root = [] if segments[0][0] == "index" else {}
        elif (segments[0][0] == "index") != isinstance(root, list):
            raise PathConflictError("root object and root array paths cannot be mixed")
        _set_path(root, segments, value)

    _assert_no_missing_slots(root)
    return root


if __name__ == "__main__":
    with open("sample.json", encoding="utf-8") as file:
        nested = json.load(file)

    flattened = flatten(nested)
    print("=== Flattened ===")
    for key, value in flattened.items():
        print(f"  {key}: {value}")

    restored = unflatten(flattened)
    print("\n=== Round-trip ===")
    print(json.dumps(restored, indent=2, ensure_ascii=False))
    assert restored == nested, "round-trip changed the input"
    print("\nOK - lossless round-trip")
