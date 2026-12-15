#!/usr/bin/env bash
# Reproduce the OCR demonstration: adds a text layer to the scanned fixture
# and writes results/scanned-ocr-output.pdf. Requires Docker.
set -euo pipefail
cd "$(dirname "$0")"
docker run --rm -v "$(pwd -W 2>/dev/null || pwd)/corpus:/data" \
  jbarlow83/ocrmypdf --skip-text -l eng scanned-image-only.pdf scanned-ocr-output.pdf
mv corpus/scanned-ocr-output.pdf results/scanned-ocr-output.pdf
