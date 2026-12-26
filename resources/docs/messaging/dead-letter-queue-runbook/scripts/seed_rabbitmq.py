"""Re-seed only the RabbitMQ lab for the replay terminal demo.

The canonical drill ends in the post-closeout state. The terminal capture
needs a fresh six-message DLQ so the replay progression is visible; SQS and
Kafka are intentionally left untouched because their canonical state is not
part of the recording.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from dlq_ops import RabbitMqLab, load_fixtures


def main() -> int:
    lab = RabbitMqLab()
    try:
        lab.seed(load_fixtures())
        print(f"reseeded {lab.dlq} with {lab.depth()} dead-lettered messages")
    finally:
        lab.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
