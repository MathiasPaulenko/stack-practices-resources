"""Compatibility imports for the original companion filename.

New code should import from ``local_rag`` directly.
"""

from local_rag import (
    CHUNKING_VERSION,
    DEFAULT_EMBEDDING_MODEL,
    DEFAULT_GENERATION_MODEL,
    Chunk,
    EmbeddingDimensionMismatch,
    EmbeddingModelMismatch,
    IngestResult,
    LocalRAGPipeline,
    chunk_document,
    chunk_text,
    collection_name_for_model,
    stable_chunk_id,
)

__all__ = [
    "CHUNKING_VERSION",
    "DEFAULT_EMBEDDING_MODEL",
    "DEFAULT_GENERATION_MODEL",
    "Chunk",
    "EmbeddingDimensionMismatch",
    "EmbeddingModelMismatch",
    "IngestResult",
    "LocalRAGPipeline",
    "chunk_document",
    "chunk_text",
    "collection_name_for_model",
    "stable_chunk_id",
]
