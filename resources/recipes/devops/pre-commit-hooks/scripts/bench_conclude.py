import subprocess
from pathlib import Path

repo = Path.cwd()
subject = subprocess.run(
    ["git", "log", "-1", "--format=%s"], cwd=repo, text=True, capture_output=True
).stdout.strip()
if subject.startswith("bench:"):
    subprocess.run(["git", "reset", "--hard", "HEAD~1"], cwd=repo, check=True, stdout=subprocess.DEVNULL)
else:
    subprocess.run(["git", "reset", "--hard", "HEAD"], cwd=repo, check=True, stdout=subprocess.DEVNULL)
