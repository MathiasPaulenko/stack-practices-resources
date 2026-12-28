#!/usr/bin/env bash
# Capture what a Pushgateway actually serves after a job pushes to it.
#
# Requires the lab compose stack:
#   docker compose -f lab/compose.lab.yml up -d pushgateway
# Then:
#   bash lab/pushgateway_capture.sh > lab/out/pushgateway-gateway.txt
#
# The timestamps vary run to run — this is a captured transcript, not a
# regenerated deterministic artifact.

set -euo pipefail

cd "$(dirname "$0")/.."

echo "# python src/pushgateway_job.py   (push_to_gateway localhost:9091)"
echo "# curl -s http://localhost:9091/metrics | grep -v '^#'"
echo
python src/pushgateway_job.py
sleep 1
curl -s http://localhost:9091/metrics \
    | grep -v '^#' \
    | grep -v '^go_\|^process_\|^pushgateway_build\|^pushgateway_http_push' \
    | sort
