"""Demonstrate the embedding-model and vector-dimension guards."""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from local_rag import EmbeddingDimensionMismatch, EmbeddingModelMismatch, LocalRAGPipeline  # noqa: E402


class ToyEmbedding:
    def __init__(self, dimensions: int) -> None:
        self.dimensions = dimensions

    def __call__(self, input: list[str]) -> list[list[float]]:
        return [[float(index + 1) / 100.0 for index in range(self.dimensions)] for _ in input]


def main() -> None:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        first = LocalRAGPipeline(
            persist_dir=tmpdir,
            embedding_model="toy-model-a",
            embedding_function=ToyEmbedding(8),
            collection_name="migration-demo",
        )
        first.upsert_document("docs/demo.md", "ChromaDB stores persistent local vectors.")
        first.close()

        try:
            LocalRAGPipeline(
                persist_dir=tmpdir,
                embedding_model="toy-model-b",
                embedding_function=ToyEmbedding(8),
                collection_name="migration-demo",
            )
        except EmbeddingModelMismatch as exc:
            print(f"model guard: {exc}")

        try:
            LocalRAGPipeline(
                persist_dir=tmpdir,
                embedding_model="toy-model-a",
                embedding_function=ToyEmbedding(16),
                collection_name="migration-demo",
            )
        except EmbeddingDimensionMismatch as exc:
            print(f"dimension guard: {exc}")


if __name__ == "__main__":
    main()
