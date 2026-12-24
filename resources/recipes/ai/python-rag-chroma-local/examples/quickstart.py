"""Minimal persistent local RAG run: ingest, retrieve, optionally generate."""

from __future__ import annotations

import argparse
import sys
from contextlib import closing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from local_rag import LocalRAGPipeline  # noqa: E402

DOCUMENTS = [
    (
        "docs/chroma.md",
        "ChromaDB persistence",
        "ChromaDB can persist vector collections on disk with PersistentClient. "
        "A collection stores documents, embeddings, metadata and IDs. "
        "Use stable IDs when a document can be updated later.",
    ),
    (
        "docs/chunking.md",
        "Chunking notes",
        "Retrieval quality depends on chunk size and overlap. Small chunks isolate "
        "facts but lose context. Large chunks preserve context but dilute the query match.",
    ),
    (
        "docs/ollama.md",
        "Local generation",
        "Ollama serves local chat models behind a small HTTP API. Retrieval can run "
        "without Ollama, but answer generation requires the Ollama daemon and a pulled model.",
    ),
]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--persist-dir", default="./chroma_db")
    parser.add_argument("--generate", action="store_true")
    parser.add_argument("--model", default="qwen2.5:0.5b")
    args = parser.parse_args()

    with closing(
        LocalRAGPipeline(
            persist_dir=args.persist_dir,
            generation_model=args.model,
            chunk_size=300,
            overlap=60,
        )
    ) as pipeline:
        for source_id, title, text in DOCUMENTS:
            result = pipeline.upsert_document(source_id, text, title=title)
            print(f"{result.status:9s} {source_id}: {result.chunks_written} chunks")

        question = "How can I run retrieval and generation locally?"
        rows = pipeline.retrieve(question, n_results=3)
        print("\nRetrieved context:")
        for row in rows:
            print(
                f"- {row['metadata']['source_id']} "
                f"distance={row['distance']:.4f}: {row['text'][:110]}"
            )

        if args.generate:
            answer = pipeline.ask(question, n_results=3)
            print("\nAnswer:")
            print(answer["answer"])
            print("Sources: " + ", ".join(source["source_id"] for source in answer["sources"]))


if __name__ == "__main__":
    main()
