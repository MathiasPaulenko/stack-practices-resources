from pathlib import Path

import tomlkit

source = Path("fixtures/commented.toml")
target = Path("results/edited-python-tomlkit.toml")

document = tomlkit.parse(source.read_text(encoding="utf-8"))
document["server"]["port"] = 9000

rendered = tomlkit.dumps(document)
target.parent.mkdir(parents=True, exist_ok=True)
target.write_text(rendered, encoding="utf-8")

print(f"port={document['server']['port']}")
print(f"comments_preserved={'# development port' in rendered}")
print(f"wrote={target.as_posix()}")
