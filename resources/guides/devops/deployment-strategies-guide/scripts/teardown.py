#!/usr/bin/env python3
"""Delete the local kind cluster used by the deployment experiment."""

import argparse
import shutil
import subprocess

CLUSTER_NAME = "deployment-strategies-lab"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--kind-bin")
    args = parser.parse_args()
    kind = args.kind_bin or shutil.which("kind")
    if not kind:
        raise SystemExit("kind was not found in PATH; pass --kind-bin")
    subprocess.run([kind, "delete", "cluster", "--name", CLUSTER_NAME], check=True)


if __name__ == "__main__":
    main()
