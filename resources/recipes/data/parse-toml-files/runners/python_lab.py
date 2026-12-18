import json
import sys
import tomllib
from datetime import date, datetime, time
from pathlib import Path

import tomli_w
import tomlkit

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"


def clean(value):
    if isinstance(value, dict):
        return {str(key): clean(item) for key, item in value.items()}
    if isinstance(value, list):
        return [clean(item) for item in value]
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    return value


def error_payload(error):
    return {
        "message": str(error),
        "line": getattr(error, "lineno", None),
        "column": getattr(error, "colno", None),
    }


def parse_fixture(fixture):
    path = ROOT / fixture
    try:
        with path.open("rb") as file:
            data = tomllib.load(file)
    except tomllib.TOMLDecodeError as error:
        return {
            "runtime": "python-tomllib",
            "fixture": fixture,
            "status": "parse-error",
            "errors": [error_payload(error)],
            "errorCount": 1,
        }

    payload = {
        "runtime": "python-tomllib",
        "fixture": fixture,
        "status": "ok",
        "errors": [],
        "errorCount": 0,
    }
    if fixture.endswith("valid.toml"):
        payload["selected"] = {
            "title": data["title"],
            "database": f"{data['database']['host']}:{data['database']['port']}",
            "servers": len(data["servers"]),
        }
    if fixture.endswith("ownership-trap.toml"):
        payload["ownership"] = {
            "featuresPath": "database.server.features" if "features" in data["database"]["server"] else "missing",
            "datesPath": "servers.1" if "started" in data["servers"][1] else "root",
            "rootKeys": sorted(data.keys()),
            "serverKeys": sorted(data["servers"][1].keys()),
        }
    if fixture.endswith("types.toml"):
        payload["types"] = {key: type(value).__name__ for key, value in data.items()}
        payload["values"] = clean(data)
    if fixture.endswith("big-int.toml"):
        payload["integer"] = {
            "status": "exact",
            "value": data["big_int"],
            "type": type(data["big_int"]).__name__,
        }
    if fixture.endswith("proto.toml"):
        payload["proto"] = {"status": "accepted", "value": data.get("__proto__")}
    if fixture.endswith("dotted-keys.toml"):
        payload["dotted"] = {
            "replicaHostPath": "database.replica.host" if data["database"]["replica"]["host"] == "replica.internal" else "missing",
            "tlsEnabledPath": "server.tls.enabled" if data["server"]["tls"]["enabled"] is True else "missing",
        }
    if fixture.endswith("literal-strings.toml"):
        payload["literalStrings"] = {
            "literalPath": data["literal_path"],
            "escapedPath": data["escaped_path"],
            "multilineLines": len(data["multiline_literal"].splitlines()),
        }
    if fixture.endswith("inline-table-v1-1.toml"):
        tls = data["server"]["tls"]
        payload["inlineTable"] = {"status": "accepted", "tlsEnabled": tls["enabled"], "alpnCount": len(tls["alpn"])}
    return payload


def parse_fixture_tomlkit(fixture):
    path = ROOT / fixture
    try:
        data = tomlkit.parse(path.read_text(encoding="utf-8"))
    except Exception as error:
        return {
            "runtime": "python-tomlkit",
            "fixture": fixture,
            "status": "parse-error",
            "errors": [{
                "message": str(error).splitlines()[0],
                "line": getattr(error, "line", None),
                "column": getattr(error, "col", None),
            }],
            "errorCount": 1,
        }

    payload = {
        "runtime": "python-tomlkit",
        "fixture": fixture,
        "status": "ok",
        "errors": [],
        "errorCount": 0,
    }
    if fixture.endswith("valid.toml"):
        payload["selected"] = {
            "title": data["title"],
            "database": f"{data['database']['host']}:{data['database']['port']}",
            "servers": len(data["servers"]),
        }
    if fixture.endswith("big-int.toml"):
        payload["integer"] = {
            "status": "exact",
            "value": int(data["big_int"]),
            "type": type(data["big_int"]).__name__,
        }
    if fixture.endswith("proto.toml"):
        payload["proto"] = {"status": "accepted", "value": str(data["__proto__"])}
    if fixture.endswith("dotted-keys.toml"):
        payload["dotted"] = {
            "replicaHostPath": "database.replica.host" if data["database"]["replica"]["host"] == "replica.internal" else "missing",
            "tlsEnabledPath": "server.tls.enabled" if data["server"]["tls"]["enabled"] is True else "missing",
        }
    if fixture.endswith("literal-strings.toml"):
        payload["literalStrings"] = {
            "literalPath": str(data["literal_path"]),
            "escapedPath": str(data["escaped_path"]),
            "multilineLines": len(str(data["multiline_literal"]).splitlines()),
        }
    if fixture.endswith("inline-table-v1-1.toml"):
        tls = data["server"]["tls"]
        payload["inlineTable"] = {"status": "accepted", "tlsEnabled": bool(tls["enabled"]), "alpnCount": len(tls["alpn"])}
    return payload


def roundtrip_tomliw():
    source = ROOT / "fixtures/commented.toml"
    target = RESULTS / "roundtrip-python-tomliw.toml"
    with source.open("rb") as file:
        data = tomllib.load(file)
    data["server"]["port"] = 9000
    rendered = tomli_w.dumps(data)
    target.write_text(rendered, encoding="utf-8")
    return {
        "runtime": "python-tomllib+tomli-w",
        "operation": "roundtrip",
        "status": "ok",
        "commentsPreserved": "# development port" in rendered,
        "port": data["server"]["port"],
        "output": rendered,
    }


def roundtrip_tomlkit():
    source = ROOT / "fixtures/commented.toml"
    target = RESULTS / "roundtrip-python-tomlkit.toml"
    document = tomlkit.parse(source.read_text(encoding="utf-8"))
    document["server"]["port"] = 9000
    rendered = tomlkit.dumps(document)
    target.write_text(rendered, encoding="utf-8")
    return {
        "runtime": "python-tomlkit",
        "operation": "roundtrip",
        "status": "ok",
        "commentsPreserved": "# development port" in rendered,
        "port": document["server"]["port"],
        "output": rendered,
    }


def main():
    RESULTS.mkdir(exist_ok=True)
    mode = sys.argv[1]
    if mode == "parse":
        payload = parse_fixture(sys.argv[2])
    elif mode == "parse-tomlkit":
        payload = parse_fixture_tomlkit(sys.argv[2])
    elif mode == "roundtrip-tomliw":
        payload = roundtrip_tomliw()
    elif mode == "roundtrip-tomlkit":
        payload = roundtrip_tomlkit()
    else:
        raise SystemExit(f"unknown mode: {mode}")
    print("RESULT_JSON=" + json.dumps(payload, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
