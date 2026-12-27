import subprocess
import sys
from pathlib import Path

count = int(sys.argv[1])
repo = Path.cwd()
files = sorted((repo / "src" / "bench").glob("file-*.js"))[:count]
if len(files) != count:
    raise SystemExit(f"expected {count} benchmark files, found {len(files)}")
for path in files:
    text = path.read_text(encoding="utf-8")
    if " = 0;" not in text:
        raise SystemExit(f"{path} is not in baseline state")
    path.write_bytes(text.replace(" = 0;", " = 1;").encode("utf-8"))
subprocess.run(["git", "add", *[str(path.relative_to(repo)) for path in files]], cwd=repo, check=True)
