"""Demonstrate update behavior: shrinking a document leaves no orphan chunks."""

from __future__ import annotations

import sys
import tempfile
from contextlib import closing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from local_rag import LocalRAGPipeline  # noqa: E402

LONG_TEXT = (
    "Redis keeps hot data in memory and can expire keys automatically. "
    "Cache entries need explicit invalidation rules. "
) * 12
SHORT_TEXT = "Redis keeps hot data in memory. Cache entries need explicit invalidation rules."


def main() -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        with closing(LocalRAGPipeline(persist_dir=tmpdir, chunk_size=220, overlap=30)) as pipeline:
            first = pipeline.upsert_document("docs/redis.md", LONG_TEXT, title="Redis notes")
            first_count = pipeline.count()
            unchanged = pipeline.upsert_document("docs/redis.md", LONG_TEXT, title="Redis notes")
            unchanged_count = pipeline.count()
            shrunk = pipeline.upsert_document("docs/redis.md", SHORT_TEXT, title="Redis notes")
            final_count = pipeline.count()

        print(f"first insert : {first.chunks_written} chunks, collection={first_count}")
        print(f"same content : {unchanged.status}, chunks_written={unchanged.chunks_written}, collection={unchanged_count}")
        print(f"after shrink : {shrunk.chunks_written} chunks, collection={final_count}")
        print("no orphan chunks remain" if final_count == shrunk.chunks_written else "orphans detected")


if __name__ == "__main__":
    main()
