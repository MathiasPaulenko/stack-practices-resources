"""Persistent local RAG pipeline with ChromaDB and explicit local embeddings.

The module is intentionally framework-free. It keeps document updates correct,
detects embedding-model mismatches, and leaves generation as a small Ollama call.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from typing import Any, Protocol

import chromadb

DEFAULT_EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
DEFAULT_GENERATION_MODEL = "qwen2.5:0.5b"
DEFAULT_MAX_OUTPUT_TOKENS = 256
CHUNKING_VERSION = "v1"

SYSTEM_PROMPT = (
    "Answer only from the provided context. If the context does not contain "
    "the answer, say that you do not have enough information. Cite the sources "
    "you used by their source_id."
)


class EmbeddingFunctionLike(Protocol):
    def __call__(self, input: list[str]) -> list[list[float]]:
        """Embed a batch of texts."""


class EmbeddingModelMismatch(RuntimeError):
    """Raised when a collection is opened with a different embedding model."""


class EmbeddingDimensionMismatch(RuntimeError):
    """Raised when stored vectors and the active embedding function disagree."""


class CallableEmbeddingFunctionAdapter:
    """Adapt a plain callable to the embedding interface used by Chroma 1.x."""

    def __init__(self, function: EmbeddingFunctionLike, model_name: str) -> None:
        self.function = function
        self.model_name = model_name

    def __call__(self, input: list[str]) -> list[list[float]]:
        return self.function(input)

    def embed_query(self, input: list[str]) -> list[list[float]]:
        return self.function(input)

    @staticmethod
    def name() -> str:
        return "local-rag-callable"

    def get_config(self) -> dict[str, str]:
        return {"model_name": self.model_name}

    def is_legacy(self) -> bool:
        return True


@dataclass(frozen=True)
class Chunk:
    id: str
    text: str
    metadata: dict[str, Any]


@dataclass(frozen=True)
class IngestResult:
    source_id: str
    status: str
    chunks_written: int
    chunks_deleted: int
    content_hash: str


def validate_chunking(chunk_size: int, overlap: int) -> None:
    if overlap < 0:
        raise ValueError("overlap cannot be negative")
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    if overlap >= chunk_size:
        raise ValueError("overlap must be smaller than chunk_size")


def _chunk_spans(text: str, chunk_size: int, overlap: int) -> list[tuple[int, int]]:
    validate_chunking(chunk_size, overlap)
    if not text.strip():
        return []

    spans: list[tuple[int, int]] = []
    start = 0
    while start < len(text):
        hard_end = min(start + chunk_size, len(text))
        end = hard_end

        if hard_end < len(text):
            earliest = start + int(chunk_size * 0.55)
            boundary = max(
                text.rfind("\n\n", earliest, hard_end),
                text.rfind(". ", earliest, hard_end),
                text.rfind("\n", earliest, hard_end),
                text.rfind(" ", earliest, hard_end),
            )
            if boundary > start:
                end = boundary + 1

        if text[start:end].strip():
            spans.append((start, end))

        if end >= len(text):
            break

        start = max(end - overlap, start + 1)
        while start < len(text) and text[start].isspace():
            start += 1

    return spans


def chunk_text(text: str, chunk_size: int = 500, overlap: int = 50) -> list[str]:
    """Split text into deterministic overlapping chunks near word boundaries."""
    return [
        text[start:end].strip()
        for start, end in _chunk_spans(text, chunk_size, overlap)
    ]


def stable_chunk_id(source_id: str, chunk_index: int) -> str:
    """Build a stable chunk ID from the source document, never list position."""
    if not source_id.strip():
        raise ValueError("source_id cannot be empty")
    digest = hashlib.sha256(source_id.encode("utf-8")).hexdigest()[:16]
    return f"{digest}-{chunk_index:04d}"


def document_fingerprint(
    text: str,
    title: str,
    metadata: dict[str, Any] | None,
    chunk_size: int,
    overlap: int,
) -> str:
    payload = {
        "text": text,
        "title": title,
        "metadata": metadata or {},
        "chunk_size": chunk_size,
        "overlap": overlap,
        "chunking_version": CHUNKING_VERSION,
    }
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def chunk_document(
    source_id: str,
    text: str,
    title: str = "",
    chunk_size: int = 500,
    overlap: int = 50,
) -> list[Chunk]:
    """Chunk one document and attach stable provenance metadata."""
    chunks = []
    for index, (start, end) in enumerate(_chunk_spans(text, chunk_size, overlap)):
        chunks.append(
            Chunk(
                id=stable_chunk_id(source_id, index),
                text=text[start:end].strip(),
                metadata={
                    "source_id": source_id,
                    "title": title,
                    "chunk_index": index,
                    "char_start": start,
                },
            )
        )
    return chunks


def collection_name_for_model(
    embedding_model: str,
    chunking_version: str = CHUNKING_VERSION,
) -> str:
    """Return a versioned collection name that changes with the embedding model."""
    slug = re.sub(r"[^a-z0-9]+", "-", embedding_model.lower()).strip("-")
    digest = hashlib.sha256(embedding_model.encode("utf-8")).hexdigest()[:8]
    suffix = f"-{digest}-{chunking_version}"
    max_slug_length = 63 - len("rag-") - len(suffix)
    return f"rag-{slug[:max_slug_length].strip('-')}{suffix}"


def _primitive_metadata(metadata: dict[str, Any] | None) -> dict[str, str | int | float | bool]:
    clean: dict[str, str | int | float | bool] = {}
    for key, value in (metadata or {}).items():
        if not isinstance(value, str | int | float | bool):
            raise TypeError(f"metadata[{key!r}] must be a string, number or boolean")
        clean[key] = value
    return clean


class LocalRAGPipeline:
    """Small persistent RAG pipeline with safe document updates."""

    def __init__(
        self,
        persist_dir: str = "./chroma_db",
        embedding_model: str = DEFAULT_EMBEDDING_MODEL,
        generation_model: str = DEFAULT_GENERATION_MODEL,
        ollama_host: str = "http://localhost:11434",
        embedding_function: EmbeddingFunctionLike | None = None,
        collection_name: str | None = None,
        chunk_size: int = 500,
        overlap: int = 50,
        max_output_tokens: int = DEFAULT_MAX_OUTPUT_TOKENS,
    ) -> None:
        validate_chunking(chunk_size, overlap)
        if max_output_tokens <= 0:
            raise ValueError("max_output_tokens must be positive")
        self.persist_dir = persist_dir
        self.embedding_model = embedding_model
        self.generation_model = generation_model
        self.ollama_host = ollama_host
        self.chunk_size = chunk_size
        self.overlap = overlap
        self.max_output_tokens = max_output_tokens

        if embedding_function is None:
            from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction

            embedding_function = SentenceTransformerEmbeddingFunction(
                model_name=embedding_model,
                device="cpu",
            )
        if not hasattr(embedding_function, "embed_query"):
            embedding_function = CallableEmbeddingFunctionAdapter(
                embedding_function,
                embedding_model,
            )
        self.embedding_function = embedding_function

        self.client = chromadb.PersistentClient(path=persist_dir)
        self.collection = self.client.get_or_create_collection(
            name=collection_name or collection_name_for_model(embedding_model),
            embedding_function=self.embedding_function,
            metadata={
                "hnsw:space": "cosine",
                "embedding_model": embedding_model,
                "chunking_version": CHUNKING_VERSION,
            },
        )
        try:
            self._assert_collection_compatible()
        except Exception:
            self.client.close()
            raise

    def _assert_collection_compatible(self) -> None:
        metadata = self.collection.metadata or {}
        stored_model = metadata.get("embedding_model")
        if stored_model and stored_model != self.embedding_model:
            raise EmbeddingModelMismatch(
                f"Collection was embedded with {stored_model!r}, not {self.embedding_model!r}. "
                "Create the versioned collection for the new model and re-ingest."
            )

        stored_chunking = metadata.get("chunking_version")
        if stored_chunking and stored_chunking != CHUNKING_VERSION:
            raise EmbeddingModelMismatch(
                f"Collection uses chunking {stored_chunking!r}, not {CHUNKING_VERSION!r}. "
                "Re-ingest into a new versioned collection."
            )

        probe_dimension = len(self.embedding_function(["dimension probe"])[0])
        existing = self.collection.get(limit=1, include=["embeddings"])
        embeddings = existing.get("embeddings")
        if embeddings is not None and len(embeddings) > 0:
            stored_dimension = len(embeddings[0])
            if stored_dimension != probe_dimension:
                raise EmbeddingDimensionMismatch(
                    f"Stored vectors have {stored_dimension} dimensions; "
                    f"{self.embedding_model!r} produces {probe_dimension}. "
                    "Re-ingest into a new collection."
                )

    def upsert_document(
        self,
        source_id: str,
        text: str,
        title: str = "",
        metadata: dict[str, Any] | None = None,
    ) -> IngestResult:
        """Insert or replace one document without leaving stale chunks behind."""
        if not source_id.strip():
            raise ValueError("source_id cannot be empty")
        if not text.strip():
            raise ValueError("document text cannot be empty")

        custom_metadata = _primitive_metadata(metadata)
        fingerprint = document_fingerprint(
            text,
            title,
            custom_metadata,
            self.chunk_size,
            self.overlap,
        )
        existing = self.collection.get(
            where={"source_id": source_id},
            include=["metadatas"],
        )
        existing_ids = list(existing.get("ids") or [])
        existing_metadatas = list(existing.get("metadatas") or [])
        existing_hashes = {
            item.get("content_hash") for item in existing_metadatas if item
        }

        if existing_ids and existing_hashes == {fingerprint}:
            return IngestResult(source_id, "unchanged", 0, 0, fingerprint)

        if existing_ids:
            self.collection.delete(ids=existing_ids)

        chunks = chunk_document(
            source_id,
            text,
            title=title,
            chunk_size=self.chunk_size,
            overlap=self.overlap,
        )
        for chunk in chunks:
            chunk.metadata.update(custom_metadata)
            chunk.metadata.update(
                {
                    "content_hash": fingerprint,
                    "embedding_model": self.embedding_model,
                    "chunking_version": CHUNKING_VERSION,
                }
            )

        if chunks:
            self.collection.upsert(
                ids=[chunk.id for chunk in chunks],
                documents=[chunk.text for chunk in chunks],
                metadatas=[chunk.metadata for chunk in chunks],
            )

        status = "updated" if existing_ids else "inserted"
        return IngestResult(source_id, status, len(chunks), len(existing_ids), fingerprint)

    def delete_document(self, source_id: str) -> int:
        """Delete every chunk belonging to one source document."""
        existing = self.collection.get(where={"source_id": source_id}, include=[])
        ids = list(existing.get("ids") or [])
        if ids:
            self.collection.delete(ids=ids)
        return len(ids)

    def count(self) -> int:
        return self.collection.count()

    def close(self) -> None:
        """Release Chroma file handles held by the persistent client."""
        self.client.close()

    def retrieve(
        self,
        query: str,
        n_results: int = 5,
        where: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        """Retrieve normalized rows for a query."""
        if not query.strip():
            raise ValueError("query cannot be empty")
        if self.count() == 0:
            return []

        results = self.collection.query(
            query_texts=[query],
            n_results=n_results,
            where=where,
        )
        if not results.get("ids") or not results["ids"][0]:
            return []

        rows = []
        for _id, document, metadata, distance in zip(
            results["ids"][0],
            results["documents"][0],
            results["metadatas"][0],
            results["distances"][0],
        ):
            rows.append(
                {
                    "id": _id,
                    "text": document,
                    "metadata": metadata,
                    "distance": float(distance),
                }
            )
        return rows

    def build_context(self, chunks: list[dict[str, Any]]) -> str:
        return "\n\n".join(
            f"[source_id: {chunk['metadata'].get('source_id', 'unknown')}]\n{chunk['text']}"
            for chunk in chunks
        )

    def generate(self, query: str, chunks: list[dict[str, Any]]) -> str:
        """Generate an answer with a local Ollama chat model."""
        import ollama

        client = ollama.Client(host=self.ollama_host, timeout=120)
        response = client.chat(
            model=self.generation_model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": (
                        f"Context:\n{self.build_context(chunks)}\n\n"
                        f"Question: {query}\nAnswer:"
                    ),
                },
            ],
            options={
                "temperature": 0,
                "seed": 42,
                "num_predict": self.max_output_tokens,
            },
            keep_alive="5m",
        )
        message = getattr(response, "message", None)
        if message is not None and hasattr(message, "content"):
            return message.content
        return response["message"]["content"]

    def ask(self, query: str, n_results: int = 5) -> dict[str, Any]:
        chunks = self.retrieve(query, n_results=n_results)
        if not chunks:
            return {
                "answer": "I do not have enough information to answer this.",
                "sources": [],
                "num_chunks": 0,
            }
        return {
            "answer": self.generate(query, chunks),
            "sources": [
                {
                    "source_id": chunk["metadata"].get("source_id"),
                    "distance": chunk["distance"],
                    "text": chunk["text"][:240],
                }
                for chunk in chunks
            ],
            "num_chunks": len(chunks),
        }
