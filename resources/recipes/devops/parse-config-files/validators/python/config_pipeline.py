import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from yaml.nodes import MappingNode, SequenceNode

ENV_NAME = re.compile(r"^[A-Z_][A-Z0-9_]*$")
ENV_TOKEN = re.compile(r"\$\{([^}]+)\}")


class DatabaseConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    host: str = Field(min_length=1)
    port: int = Field(ge=1, le=65535)
    username: str = Field(min_length=1)
    password: str = Field(min_length=8)


class AppConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    appName: str = Field(min_length=1)
    version: str
    country: str = Field(min_length=2, max_length=2)
    environment: Literal["dev", "staging", "prod"] = "dev"
    debug: bool = False
    allowedOrigins: list[str] = Field(default_factory=list)
    database: DatabaseConfig


def load_structured(path: Path) -> Any:
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".json":
        return json.loads(text)
    return yaml.safe_load(text)


def deep_merge(base: Any, overlay: Any) -> Any:
    if isinstance(base, dict) and isinstance(overlay, dict):
        merged = dict(base)
        for key, value in overlay.items():
            merged[key] = deep_merge(merged[key], value) if key in merged else value
        return merged
    return overlay


def resolve_env(value: Any, path: tuple[str, ...] = ()) -> Any:
    if isinstance(value, dict):
        return {key: resolve_env(item, path + (str(key),)) for key, item in value.items()}
    if isinstance(value, list):
        return [resolve_env(item, path + (str(index),)) for index, item in enumerate(value)]
    if not isinstance(value, str):
        return value

    def replacement(match: re.Match[str]) -> str:
        name = match.group(1)
        if not ENV_NAME.match(name):
            raise ValueError(f"{'.'.join(path)}: invalid environment variable name {name!r}")
        if name not in os.environ:
            raise ValueError(f"{'.'.join(path)}: required environment variable {name} is not set")
        return os.environ[name]

    return ENV_TOKEN.sub(replacement, value)


def path_marks(text: str) -> dict[tuple[str, ...], tuple[int, int]]:
    root = yaml.compose(text)
    marks: dict[tuple[str, ...], tuple[int, int]] = {}

    def walk(node, path=()):
        marks[path] = (node.start_mark.line + 1, node.start_mark.column + 1)
        if isinstance(node, MappingNode):
            for key_node, value_node in node.value:
                walk(value_node, path + (key_node.value,))
        elif isinstance(node, SequenceNode):
            for index, item in enumerate(node.value):
                walk(item, path + (str(index),))

    if root is not None:
        walk(root)
    return marks


def mark_for(marks: dict[tuple[str, ...], tuple[int, int]], loc) -> tuple[int, int] | None:
    path = tuple(str(part) for part in loc)
    while True:
        if path in marks:
            return marks[path]
        if not path:
            return None
        path = path[:-1]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("base")
    parser.add_argument("overlay")
    args = parser.parse_args()
    base_path = Path(args.base)
    overlay_path = Path(args.overlay)
    merged = deep_merge(load_structured(base_path), load_structured(overlay_path))
    try:
        resolved = resolve_env(merged)
    except ValueError as exc:
        print(f"ERROR {exc}")
        return 1

    try:
        config = AppConfig.model_validate(resolved)
    except ValidationError as exc:
        marks = path_marks(base_path.read_text(encoding="utf-8"))
        for item in exc.errors():
            loc = ".".join(str(part) for part in item["loc"])
            mark = mark_for(marks, item["loc"])
            where = f"{base_path.name}:{mark[0]}:{mark[1]}" if mark else base_path.name
            print(f"ERROR {where} {loc or '(root)'} — {item['msg']}; input={item.get('input')!r}")
        return 1

    rendered = config.model_dump()
    rendered["database"]["password"] = "<redacted>"
    print(json.dumps(rendered, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
