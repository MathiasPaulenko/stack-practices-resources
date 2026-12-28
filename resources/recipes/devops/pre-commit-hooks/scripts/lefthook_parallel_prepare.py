import subprocess
import sys
from pathlib import Path

count = int(sys.argv[1])
mode = sys.argv[2]
if mode not in {"serial", "parallel"}:
    raise SystemExit(f"unknown lefthook mode: {mode}")

repo = Path.cwd()
parallel = "true" if mode == "parallel" else "false"
config = f'''pre-commit:
  parallel: {parallel}
  jobs:
    - name: eslint-readonly
      glob: "*.{{js,mjs,cjs}}"
      run: npx eslint {{staged_files}}
    - name: prettier-readonly
      glob: "*.{{js,mjs,cjs}}"
      run: npx prettier --check {{staged_files}}
'''
(repo / "lefthook.yml").write_bytes(config.encode("utf-8"))

files = sorted((repo / "src" / "bench").glob("file-*.js"))[:count]
if len(files) != count:
    raise SystemExit(f"expected {count} benchmark files, found {len(files)}")
for path in files:
    text = path.read_text(encoding="utf-8")
    if " = 0;" not in text:
        raise SystemExit(f"{path} is not in baseline state")
    path.write_bytes(text.replace(" = 0;", " = 1;").encode("utf-8"))
subprocess.run(["git", "add", *[str(path.relative_to(repo)) for path in files]], cwd=repo, check=True)
