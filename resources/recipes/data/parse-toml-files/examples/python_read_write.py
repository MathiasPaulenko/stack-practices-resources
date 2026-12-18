import tomllib
from pathlib import Path

import tomli_w

source = Path("fixtures/valid.toml")
target = Path("results/generated-python.toml")

with source.open("rb") as file:
    config = tomllib.load(file)

print(f"title={config['title']}")
print(f"database={config['database']['host']}:{config['database']['port']}")
print(f"servers={len(config['servers'])}")

generated = {
    "title": config["title"],
    "debug": True,
    "database": config["database"],
    "servers": config["servers"],
}
target.parent.mkdir(parents=True, exist_ok=True)
with target.open("wb") as file:
    tomli_w.dump(generated, file)

print(f"wrote={target.as_posix()}")
