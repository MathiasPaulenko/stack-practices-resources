"""Tiny deterministic target used to exercise the three harness implementations."""

import sys

for line in sys.stdin:
    print(line.strip().upper()[::-1])
