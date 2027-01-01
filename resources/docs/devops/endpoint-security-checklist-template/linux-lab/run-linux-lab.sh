#!/bin/bash
# Build the pinned osquery Linux image and run both query files through osqueryi
# inside it, capturing the transcript to evidence/linux-container-run.txt.
#
# What this proves: on a real Linux kernel the legacy queries fail differently
# than on Windows (or fail silently, which is worse), and every posix-tagged
# corrected query executes against the real osquery Linux tables — the columns
# and joins the schema validator approves also resolve at runtime. Rows describe
# what the container can see (its own process namespace and the docker VM's
# /sys), which is exactly the host-scoping the page explains.
# Requires: docker with the Linux engine running.
set -uo pipefail
cd "$(dirname "$0")/.."

echo "== building pinned osquery ${OSQUERY_VERSION:-5.24.1} linux image =="
docker build -t endpoint-osquery-lab linux-lab/ || exit 1

echo "== running both query files inside the container =="
{
  echo "# linux container run transcript"
  echo "# image: ubuntu:24.04 + osquery 5.24.1-1.linux_amd64.deb (pinned in linux-lab/Dockerfile)"
  echo "# rows describe the container's view: its PID namespace and the docker VM's /sys"
  echo
  echo "## part 1: the legacy file on a real linux kernel"
  echo
  MSYS_NO_PATHCONV=1 docker run --rm -v "$PWD:/work" -w /work endpoint-osquery-lab \
    python3 run_osquery_file.py queries/legacy-queries-2026.sql
  echo
  echo "## part 2: the corrected file on a real linux kernel"
  echo
  MSYS_NO_PATHCONV=1 docker run --rm -v "$PWD:/work" -w /work endpoint-osquery-lab \
    python3 run_osquery_file.py queries/endpoint-compliance.sql
  ec=$?
  echo
  echo "container exit code: $ec"
} | tee evidence/linux-container-run.txt
