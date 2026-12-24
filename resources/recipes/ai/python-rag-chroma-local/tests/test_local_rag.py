from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import local_rag  # noqa: E402
from local_rag import (  # noqa: E402
    EmbeddingDimensionMismatch,
    EmbeddingModelMismatch,
    LocalRAGPipeline,
    chunk_document,
    chunk_text,
    collection_name_for_model,
    document_fingerprint,
    stable_chunk_id,
)


class HashEmbeddingFunction:
    """Deterministic embedding function for lifecycle tests."""

    def __init__(self, dimensions: int = 8):
        self.dimensions = dimensions

    def __call__(self, input: list[str]) -> list[list[float]]:
        vectors = []
        for text in input:
            digest = hashlib.sha256(text.encode("utf-8")).digest()
            vectors.append([
                digest[i % len(digest)] / 255.0 for i in range(self.dimensions)
            ])
        return vectors

    @staticmethod
    def name() -> str:
        return "hash-embedding-test"

    def get_config(self) -> dict:
        return {"dimensions": self.dimensions}

    @staticmethod
    def build_from_config(config: dict) -> "HashEmbeddingFunction":
        return HashEmbeddingFunction(config["dimensions"])

    def embed_query(self, input: list[str]) -> list[list[float]]:
        return self(input)

    def default_space(self) -> str:
        return "cosine"

    def supported_spaces(self) -> list[str]:
        return ["cosine", "l2", "ip"]

    def is_legacy(self) -> bool:
        return False


def make_pipeline(tmp_path: Path, model: str = "hash-test", dimensions: int = 8, collection_name: str | None = None) -> LocalRAGPipeline:
    return LocalRAGPipeline(
        persist_dir=str(tmp_path / "chroma"),
        embedding_model=model,
        embedding_function=HashEmbeddingFunction(dimensions),
        collection_name=collection_name,
    )


def test_chunk_text_rejects_overlap_greater_than_or_equal_to_size() -> None:
    with pytest.raises(ValueError, match="overlap"):
        chunk_text("abc" * 100, chunk_size=20, overlap=20)


def test_chunk_text_prefers_word_boundaries() -> None:
    text = "alpha beta gamma delta epsilon zeta eta theta"
    chunks = chunk_text(text, chunk_size=24, overlap=4)

    assert chunks
    assert all(chunk.strip() == chunk for chunk in chunks)
    assert not any(chunk.endswith(" ") for chunk in chunks)


def test_stable_chunk_id_depends_on_source_not_ingest_position() -> None:
    first = stable_chunk_id("docs/readme.md", 0)
    same = stable_chunk_id("docs/readme.md", 0)
    other_document = stable_chunk_id("docs/other.md", 0)
    other_chunk = stable_chunk_id("docs/readme.md", 1)

    assert first == same
    assert first != other_document
    assert first != other_chunk


def test_document_fingerprint_tracks_every_input_that_changes_retrieval_units(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    base = document_fingerprint("text", "title", {"lang": "en"}, 500, 50)

    assert base != document_fingerprint("edited", "title", {"lang": "en"}, 500, 50)
    assert base != document_fingerprint("text", "edited", {"lang": "en"}, 500, 50)
    assert base != document_fingerprint("text", "title", {"lang": "es"}, 500, 50)
    assert base != document_fingerprint("text", "title", {"lang": "en"}, 300, 50)
    assert base != document_fingerprint("text", "title", {"lang": "en"}, 500, 0)

    monkeypatch.setattr(local_rag, "CHUNKING_VERSION", "v2")
    assert base != document_fingerprint("text", "title", {"lang": "en"}, 500, 50)


def test_collection_name_is_versioned_by_model_and_chunking_version() -> None:
    assert collection_name_for_model("model-a") != collection_name_for_model("model-b")
    assert collection_name_for_model("model-a", "v1") != collection_name_for_model("model-a", "v2")
    assert collection_name_for_model("model-a").startswith("rag-")
    assert len(collection_name_for_model("sentence-transformers/all-MiniLM-L6-v2")) <= 63


def test_chunk_document_uses_stable_ids_and_source_metadata() -> None:
    text = "alpha beta gamma " * 80
    chunks = chunk_document("docs/readme.md", text, title="Readme", chunk_size=120, overlap=20)

    assert len(chunks) > 1
    assert all(chunk.id.startswith(stable_chunk_id("docs/readme.md", 0).rsplit("-", 1)[0]) for chunk in chunks)
    assert all(chunk.metadata["source_id"] == "docs/readme.md" for chunk in chunks)
    assert all(chunk.metadata["title"] == "Readme" for chunk in chunks)


def test_upsert_document_shrinks_without_orphan_chunks(tmp_path: Path) -> None:
    pipeline = make_pipeline(tmp_path)
    long_text = "Redis caches values in memory. " * 120
    short_text = "Redis caches values in memory."

    first = pipeline.upsert_document("docs/redis.md", long_text, title="Redis")
    assert first.status == "inserted"
    assert first.chunks_written > 1

    updated = pipeline.upsert_document("docs/redis.md", short_text, title="Redis")

    assert updated.status == "updated"
    assert updated.chunks_deleted == first.chunks_written
    assert updated.chunks_written == 1
    assert pipeline.count() == 1


def test_plain_callable_embedding_is_adapted_for_chroma(tmp_path: Path) -> None:
    def plain_embed(input: list[str]) -> list[list[float]]:
        return HashEmbeddingFunction(dimensions=8)(input)

    pipeline = LocalRAGPipeline(
        persist_dir=str(tmp_path / "chroma"),
        embedding_model="hash-test",
        embedding_function=plain_embed,
    )
    pipeline.upsert_document("docs/redis.md", "Redis caches values in memory. " * 20)

    rows = pipeline.retrieve("memory cache", n_results=2)

    assert rows
    assert rows[0]["metadata"]["source_id"] == "docs/redis.md"


def test_delete_document_removes_every_chunk_for_that_source(tmp_path: Path) -> None:
    pipeline = make_pipeline(tmp_path)
    pipeline.upsert_document("docs/redis.md", "Redis caches values in memory. " * 60)
    pipeline.upsert_document("docs/postgres.md", "PostgreSQL stores rows in tables. " * 30)
    redis_count = len(pipeline.retrieve("memory cache", n_results=20, where={"source_id": "docs/redis.md"}))
    total_before = pipeline.count()

    deleted = pipeline.delete_document("docs/redis.md")

    assert deleted == redis_count
    assert pipeline.count() == total_before - redis_count
    assert pipeline.retrieve("memory cache", n_results=5, where={"source_id": "docs/redis.md"}) == []
    assert pipeline.retrieve("rows tables", n_results=5, where={"source_id": "docs/postgres.md"})


def test_reingesting_unchanged_document_is_noop(tmp_path: Path) -> None:
    pipeline = make_pipeline(tmp_path)
    text = "PostgreSQL transactions group statements atomically. " * 30

    first = pipeline.upsert_document("docs/transactions.md", text)
    second = pipeline.upsert_document("docs/transactions.md", text)

    assert first.status == "inserted"
    assert second.status == "unchanged"
    assert second.chunks_written == 0
    assert pipeline.count() == first.chunks_written


def test_persistence_survives_reopening_the_collection(tmp_path: Path) -> None:
    first = make_pipeline(tmp_path)
    first.upsert_document("docs/redis.md", "Redis supports strings, hashes, lists and sets. " * 20)
    expected_count = first.count()

    reopened = make_pipeline(tmp_path)

    assert reopened.count() == expected_count
    rows = reopened.retrieve("Which data structures does Redis support?", n_results=2)
    assert rows
    assert rows[0]["metadata"]["source_id"] == "docs/redis.md"


def test_collection_metadata_rejects_different_model_with_same_dimensions(tmp_path: Path) -> None:
    collection_name = "model-compatibility-test"
    make_pipeline(tmp_path, model="model-a", dimensions=8, collection_name=collection_name).upsert_document(
        "docs/a.md", "alpha beta gamma"
    )

    with pytest.raises(EmbeddingModelMismatch, match="model-a"):
        make_pipeline(tmp_path, model="model-b", dimensions=8, collection_name=collection_name)


def test_dimension_mismatch_is_detected_for_legacy_collections(tmp_path: Path) -> None:
    import chromadb

    persist_dir = str(tmp_path / "chroma")
    client = chromadb.PersistentClient(path=persist_dir)
    legacy_ef = HashEmbeddingFunction(dimensions=8)
    collection = client.create_collection(
        name="legacy-collection",
        embedding_function=legacy_ef,
        metadata={"hnsw:space": "cosine"},
    )
    collection.add(ids=["legacy-1"], documents=["legacy document"])

    with pytest.raises(EmbeddingDimensionMismatch, match="8"):
        LocalRAGPipeline(
            persist_dir=persist_dir,
            embedding_model="hash-test",
            embedding_function=HashEmbeddingFunction(dimensions=4),
            collection_name="legacy-collection",
        )


def test_retrieve_returns_normalized_rows_and_applies_metadata_filters(tmp_path: Path) -> None:
    pipeline = make_pipeline(tmp_path)
    pipeline.upsert_document("docs/redis.md", "Redis caches values in memory. " * 30)
    pipeline.upsert_document("docs/postgres.md", "PostgreSQL stores rows in tables. " * 30)

    rows = pipeline.retrieve("memory cache", n_results=3)
    assert rows
    assert {"text", "metadata", "distance"} <= set(rows[0])
    assert isinstance(rows[0]["distance"], float)

    filtered = pipeline.retrieve("memory cache", n_results=5, where={"source_id": "docs/postgres.md"})
    assert filtered
    assert {row["metadata"]["source_id"] for row in filtered} == {"docs/postgres.md"}


def test_generation_request_is_grounded_and_ask_returns_structured_sources(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pipeline = make_pipeline(tmp_path)
    pipeline.upsert_document("docs/redis.md", "Redis caches values in memory. " * 20)

    captured = {}

    class FakeClient:
        def __init__(self, host: str, timeout: int) -> None:
            captured["host"] = host
            captured["timeout"] = timeout

        def chat(self, **kwargs):
            captured["chat"] = kwargs
            return {"message": {"content": "grounded answer"}}

    import ollama

    monkeypatch.setattr(ollama, "Client", FakeClient)
    result = pipeline.ask("Where are values cached?", n_results=2)

    chat = captured["chat"]
    user_message = chat["messages"][1]["content"]
    assert captured["timeout"] == 120
    assert chat["model"] == pipeline.generation_model
    assert chat["messages"][0]["role"] == "system"
    assert "Answer only from the provided context" in chat["messages"][0]["content"]
    assert "[source_id: docs/redis.md]" in user_message
    assert "Question: Where are values cached?" in user_message
    assert chat["options"] == {"temperature": 0, "seed": 42, "num_predict": 256}
    assert chat["keep_alive"] == "5m"
    assert result["answer"] == "grounded answer"
    assert result["num_chunks"] == len(result["sources"])
    assert result["sources"][0]["source_id"] == "docs/redis.md"
    assert isinstance(result["sources"][0]["distance"], float)


def test_generation_rejects_nonpositive_output_cap(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="max_output_tokens"):
        LocalRAGPipeline(
            persist_dir=str(tmp_path / "chroma"),
            embedding_model="hash-test",
            embedding_function=HashEmbeddingFunction(8),
            max_output_tokens=0,
        )


def test_page_usage_example_runs_and_prints_real_retrieval(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    env = os.environ.copy()
    env["PYTHONPATH"] = str(root) + os.pathsep + env.get("PYTHONPATH", "")

    completed = subprocess.run(
        [sys.executable, str(root / "examples" / "page_usage.py")],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )

    assert completed.returncode == 0, completed.stderr
    assert "inserted  docs/chroma.md: 1 chunks" in completed.stdout
    assert "inserted  docs/chunking.md: 1 chunks" in completed.stdout
    assert "inserted  docs/ollama.md: 1 chunks" in completed.stdout
    assert "Retrieved context:" in completed.stdout
    assert "- docs/ollama.md distance=" in completed.stdout


def test_close_releases_persistent_files_for_cleanup(tmp_path: Path) -> None:
    pipeline = make_pipeline(tmp_path)
    pipeline.upsert_document("docs/redis.md", "Redis caches values in memory. " * 20)
    persist_dir = Path(pipeline.persist_dir)

    pipeline.close()

    shutil.rmtree(persist_dir)
    assert not persist_dir.exists()
