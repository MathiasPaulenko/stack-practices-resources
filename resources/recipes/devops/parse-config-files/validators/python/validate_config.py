import argparse
import json
import sys
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError


def model_for(strict: bool):
    class DatabaseConfig(BaseModel):
        model_config = ConfigDict(extra="forbid", strict=strict)
        host: str = Field(min_length=1)
        port: int = Field(ge=1, le=65535)
        username: str = Field(min_length=1)
        password: str = Field(min_length=8)

    class AppConfig(BaseModel):
        model_config = ConfigDict(extra="forbid", strict=strict)
        appName: str = Field(min_length=1)
        version: str
        country: str = Field(min_length=2, max_length=2)
        environment: Literal["dev", "staging", "prod"] = "dev"
        debug: bool = False
        allowedOrigins: list[str] = Field(default_factory=list)
        database: DatabaseConfig

    return AppConfig


def load_file(path: Path):
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".json":
        return json.loads(text)
    return yaml.safe_load(text)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("fixture")
    parser.add_argument("--mode", choices=["lax", "strict"], default="strict")
    args = parser.parse_args()
    fixture = Path(args.fixture)
    validator = f"python-pydantic-{args.mode}"
    try:
        raw = load_file(fixture)
    except Exception as exc:
        print(f"PARSE_ERROR {type(exc).__name__}: {exc}")
        payload = {"validator": validator, "fixture": fixture.name, "status": "parse-error", "errors": [{"path": "", "type": type(exc).__name__, "message": str(exc)}]}
        print(f"RESULT_JSON={json.dumps(payload, ensure_ascii=False)}")
        return 2

    try:
        config = model_for(args.mode == "strict").model_validate(raw)
    except ValidationError as exc:
        errors = []
        for item in exc.errors():
            loc = ".".join(str(part) for part in item["loc"])
            inp = repr(item.get("input"))
            errors.append({"path": loc, "type": item["type"], "message": item["msg"], "input": inp})
            print(f"ERROR path={loc or '(root)'} type={item['type']} input={inp} msg={item['msg']}")
        payload = {"validator": validator, "fixture": fixture.name, "status": "invalid", "errors": errors}
        print(f"RESULT_JSON={json.dumps(payload, ensure_ascii=False)}")
        print(f"STATUS=invalid errors={len(errors)} mode={args.mode}")
        return 1

    print(f"STATUS=valid mode={args.mode} appName={config.appName} port={config.database.port}")
    payload = {"validator": validator, "fixture": fixture.name, "status": "valid", "errors": [], "config": config.model_dump()}
    print(f"RESULT_JSON={json.dumps(payload, ensure_ascii=False)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
