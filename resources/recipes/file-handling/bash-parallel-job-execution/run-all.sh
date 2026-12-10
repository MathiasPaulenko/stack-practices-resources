#!/usr/bin/env bash
# Runs the whole evidence suite in one go and records tool versions.
# Designed to run inside the Docker image:
#   docker build -t sp-parallel-lab .
#   docker run --rm -v "$PWD:/work" sp-parallel-lab bash run-all.sh
set -uo pipefail
cd "$(dirname "$0")"

mkdir -p evidence
{
    echo "captured: $(date -u '+%Y-%m-%d %H:%M:%S UTC')"
    parallel --version | head -1
    echo "bash $(bash --version | head -1)"
    xargs --version | head -1
    timeout --version | head -1
    awk --version 2>/dev/null | head -1 || awk -W version 2>&1 | head -1
    echo "os: $(. /etc/os-release 2>/dev/null && echo "$PRETTY_NAME" || uname -a)"
} | tee evidence/versions.txt

for exp in exp1-mixed-batch exp2-xargs-semantics exp3-resume-modes exp4-backoff-vs-retries exp5-interrupt-resume exp6-timeout-sizing; do
    echo
    echo "=== $exp ==="
    bash "$exp.sh" 2>&1 | tail -5
done

echo
echo "evidence tree:"
find evidence -type f | sort
