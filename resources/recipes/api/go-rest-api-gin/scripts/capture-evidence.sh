#!/bin/sh
set -eu

cd "$(dirname "$0")/.."
mkdir -p evidence
raw_output=evidence/.go-test-output.raw
if go test -count=1 ./... > "$raw_output" 2>&1; then
  test_status=0
else
  test_status=1
fi
sed -E -e '/^go: downloading /d' -e 's/[0-9]+\.[0-9]+s/elapsed/g' "$raw_output" > evidence/go-test-output.txt
rm "$raw_output"
cat evidence/go-test-output.txt
if [ "$test_status" -ne 0 ]; then
  exit 1
fi
go run ./cmd/evidence
