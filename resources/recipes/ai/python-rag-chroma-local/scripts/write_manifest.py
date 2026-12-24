"""Write the measurement manifest for the local RAG evidence pack."""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MEASURED_AT = "2026-12-24"
MODELS = [
    "sentence-transformers/all-MiniLM-L6-v2",
    "BAAI/bge-m3",
    "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1",
]
PACKAGES = [
    "chromadb",
    "sentence-transformers",
    "ollama",
    "numpy",
    "pytest",
    "psutil",
    "matplotlib",
]
SOURCE_FILES = [
    "local_rag.py",
    "tests/test_local_rag.py",
    "tests/test_evidence_artifacts.py",
    "scripts/build_dataset.py",
    "scripts/evaluate_retrieval.py",
    "scripts/benchmark_scaling.py",
    "scripts/benchmark_reranker.py",
    "scripts/analyze_reranker_shift.py",
    "scripts/benchmark_generation_latency.py",
    "scripts/generate_visuals.py",
    "scripts/write_manifest.py",
    "data/corpus.jsonl",
    "data/gold_queries.jsonl",
    "examples/quickstart.py",
    "examples/page_usage.py",
    "examples/update_semantics.py",
    "examples/check_environment.py",
    "examples/model_mismatch.py",
]
ARTIFACT_FILES = [
    "artifacts/retrieval/retrieval-per-query.csv",
    "artifacts/retrieval/retrieval-summary.csv",
    "artifacts/retrieval/retrieval-run-metadata.json",
    "artifacts/scaling/scaling-summary.csv",
    "artifacts/scaling/scaling-summary.json",
    "artifacts/scaling/raw/scaling-1000.json",
    "artifacts/scaling/raw/scaling-5000.json",
    "artifacts/scaling/raw/scaling-10000.json",
    "artifacts/scaling/raw/scaling-20000.json",
    "artifacts/scaling/raw/scaling-50000.json",
    "artifacts/reranker/reranker-per-query.csv",
    "artifacts/reranker/reranker-summary.csv",
    "artifacts/reranker/reranker-metadata.json",
    "artifacts/reranker/reranker-rank-shift.csv",
    "artifacts/reranker/reranker-shift-summary.csv",
    "artifacts/generation/generation-latency-per-query.csv",
    "artifacts/generation/generation-latency-summary.csv",
    "artifacts/generation/generation-latency-metadata.json",
    "artifacts/examples/quickstart.txt",
    "artifacts/examples/page-usage.txt",
    "artifacts/examples/update-semantics.txt",
    "artifacts/examples/environment.txt",
    "artifacts/examples/generation.txt",
    "artifacts/examples/pytest.txt",
    "artifacts/examples/model-mismatch.txt",
    "artifacts/visuals/rag-retrieval-heatmap.en.svg",
    "artifacts/visuals/rag-retrieval-heatmap.es.svg",
    "artifacts/visuals/rag-retrieval-heatmap-mobile.en.svg",
    "artifacts/visuals/rag-retrieval-heatmap-mobile.es.svg",
    "artifacts/visuals/rag-chroma-scaling.en.svg",
    "artifacts/visuals/rag-chroma-scaling.es.svg",
    "artifacts/visuals/rag-chroma-scaling-mobile.en.svg",
    "artifacts/visuals/rag-chroma-scaling-mobile.es.svg",
    "artifacts/visuals/rag-reranker-tradeoff.en.svg",
    "artifacts/visuals/rag-reranker-tradeoff.es.svg",
    "artifacts/visuals/rag-reranker-tradeoff-mobile.en.svg",
    "artifacts/visuals/rag-reranker-tradeoff-mobile.es.svg",
    "artifacts/visuals/rag-reranker-rank-shift.en.svg",
    "artifacts/visuals/rag-reranker-rank-shift.es.svg",
    "artifacts/visuals/rag-reranker-rank-shift-mobile.en.svg",
    "artifacts/visuals/rag-reranker-rank-shift-mobile.es.svg",
    "artifacts/visuals/rag-generation-latency.en.svg",
    "artifacts/visuals/rag-generation-latency.es.svg",
    "artifacts/visuals/rag-generation-latency-mobile.en.svg",
    "artifacts/visuals/rag-generation-latency-mobile.es.svg",
]


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def nvidia_gpu() -> str:
    if not shutil.which("nvidia-smi"):
        return "not detected"
    completed = subprocess.run(
        [
            "nvidia-smi",
            "--query-gpu=name,memory.total,driver_version",
            "--format=csv,noheader",
        ],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    return completed.stdout.strip() or "not detected"


def model_revisions() -> dict[str, str]:
    try:
        from huggingface_hub import model_info
    except Exception:
        return {}
    revisions = {}
    for model in MODELS:
        try:
            revisions[model] = model_info(model).sha
        except Exception as exc:
            revisions[model] = f"unresolved: {exc.__class__.__name__}"
    return revisions


def main() -> None:
    import psutil

    manifest = {
        "methodology": {
            "measuredAt": MEASURED_AT,
            "retrievalHarness": "scripts/evaluate_retrieval.py",
            "scalingHarness": "scripts/benchmark_scaling.py",
            "rerankHarness": "scripts/benchmark_reranker.py",
            "rankShiftHarness": "scripts/analyze_reranker_shift.py",
            "generationLatencyHarness": "scripts/benchmark_generation_latency.py",
            "evaluatesGeneration": False,
            "measuresGenerationLatency": True,
            "generationNote": "Retrieval evidence does not require Ollama. Generation latency is measured separately with qwen2.5:0.5b and a 256-token output cap; answer quality is not evaluated.",
            "corpus": "20 paired StackPractices recipes, EN/ES variants, frozen at 1200 characters per document",
            "queries": "30 intent-labeled queries with expected pair and target language; 8 cross-language target probes",
            "scalingVectors": "synthetic neighbors of embeddings computed from the frozen real corpus; each size in a fresh process",
        },
        "hardware": {
            "platform": platform.platform(),
            "machine": platform.machine(),
            "processor": platform.processor(),
            "logicalCpuCount": os.cpu_count(),
            "totalMemoryGb": round(psutil.virtual_memory().total / 1024**3, 2),
            "nvidiaGpu": nvidia_gpu(),
        },
        "runtime": {
            "python": sys.version.split()[0],
            "packages": {package: importlib.metadata.version(package) for package in PACKAGES},
        },
        "embeddingModels": model_revisions(),
        "sourceHashes": {
            file: sha256_file(ROOT / file)
            for file in SOURCE_FILES
            if (ROOT / file).exists()
        },
        "artifactHashes": {
            file: sha256_file(ROOT / file)
            for file in ARTIFACT_FILES
            if (ROOT / file).exists()
        },
    }
    output = ROOT / "artifacts" / "run-manifest.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
