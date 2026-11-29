#!/usr/bin/env bash
# Atomic write + chunked helpers for large files.
set -euo pipefail

atomic_write() {
    local output="$1"
    local content="$2"
    local tmp="${output}.tmp.$$"
    printf '%s' "$content" > "$tmp"
    mv "$tmp" "$output"
}

split_large_file() {
    local input="$1"
    local prefix="${2:-chunk_}"
    local chunk_size="${3:-100M}"
    split -b "$chunk_size" -d --numeric-suffixes=1 -a 3 "$input" "$prefix"
}

# Usage:
#   atomic_write /tmp/config.txt "key=value"
#   split_large_file /tmp/large.bin part_ 50M
