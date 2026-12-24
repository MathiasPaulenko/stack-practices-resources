"""Check the local RAG environment before debugging retrieval quality."""

from __future__ import annotations

import importlib.metadata
import sys
import tempfile
from contextlib import closing
from pathlib import Path

import chromadb
import ollama
import sentence_transformers

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from local_rag import DEFAULT_EMBEDDING_MODEL, DEFAULT_GENERATION_MODEL, LocalRAGPipeline  # noqa: E402


def main() -> None:
    print(f"chromadb={chromadb.__version__}")
    print(f"sentence-transformers={sentence_transformers.__version__}")
    print(f"ollama-python={importlib.metadata.version('ollama')}")

    with tempfile.TemporaryDirectory() as tmpdir:
        with closing(LocalRAGPipeline(persist_dir=tmpdir)) as pipeline:
            dimensions = len(pipeline.embedding_function(["dimension probe"])[0])
        print(f"embedding_model={DEFAULT_EMBEDDING_MODEL} dimensions={dimensions}")

    try:
        client = ollama.Client(timeout=2)
        response = client.list()
        models = [getattr(model, "model", None) or model.get("model", "") for model in response.models]
    except Exception as exc:  # the daemon is optional for retrieval-only use
        print(f"ollama_daemon=unavailable ({exc.__class__.__name__})")
        return

    print("ollama_daemon=available")
    print(f"generation_model={DEFAULT_GENERATION_MODEL} pulled={DEFAULT_GENERATION_MODEL in models}")
    if models:
        print(f"ollama_models={len(models)} installed")


if __name__ == "__main__":
    main()
