import subprocess
import sys
from pathlib import Path


def main() -> None:
    child = Path(__file__).with_name("child_jobs.py")
    subprocess.run([sys.executable, str(child)], check=True)


if __name__ == "__main__":
    main()
