#!/usr/bin/env bash
# Quick smoke check: build the Go single-stage baseline and the optimized
# multi-stage image, then print their sizes and layer breakdown.
set -euo pipefail

cd "$(dirname "$0")"
context="$(mktemp -d -p . msopt-verify.XXXXXX)"
trap 'rm -rf "$context"' EXIT
cp go.mod go.sum server.go "$context/"
cp Dockerfile.go-optimized "$context/"
cp benchmarks/go/Dockerfile.baseline "$context/"

echo "==> Building single-stage Go baseline"
docker build -f "$context/Dockerfile.baseline" -t msopt:go-baseline "$context"

echo "==> Building optimized multi-stage Go image"
docker build -f "$context/Dockerfile.go-optimized" -t msopt:go-optimized "$context"

echo "==> Sizes"
docker images --format "{{.Repository}}:{{.Tag}}\t{{.Size}}" | grep '^msopt:go-'

echo "==> Optimized layer breakdown"
docker history msopt:go-optimized --no-trunc --format "{{.Size}}\t{{.CreatedBy}}"

echo "==> Full matrix: python benchmarks/measure_builds.py --clean-cache-mounts"
