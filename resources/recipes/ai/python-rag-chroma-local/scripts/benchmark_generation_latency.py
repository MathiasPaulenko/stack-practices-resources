"""Measure cold and warm end-to-end latency of the local RAG pipeline."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from local_rag import DEFAULT_GENERATION_MODEL, DEFAULT_MAX_OUTPUT_TOKENS, SYSTEM_PROMPT, LocalRAGPipeline  # noqa: E402
from scripts.evaluate_retrieval import load_jsonl, percentile  # noqa: E402

EMBEDDING_MODEL = "BAAI/bge-m3"
CHUNK_SIZE = 800
OVERLAP = 100
N_RESULTS = 5
OLLAMA_HOST = "http://localhost:11434"


def duration_ms(value: int | float | None) -> float:
    return round((value or 0) / 1_000_000, 3)


def response_content(response: Any) -> str:
    message = getattr(response, "message", None)
    if message is not None and hasattr(message, "content"):
        return message.content
    return response["message"]["content"]


def response_value(response: Any, key: str) -> int:
    value = getattr(response, key, None)
    if value is None and isinstance(response, dict):
        value = response.get(key)
    return int(value or 0)


def compact_excerpt(text: str, limit: int = 160) -> str:
    return re.sub(r"\s+", " ", text).strip()[:limit]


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


def ollama_ps() -> str:
    if not shutil.which("ollama"):
        return "ollama CLI not found"
    completed = subprocess.run(
        ["ollama", "ps"],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    return completed.stdout.strip()


def measure_query(
    pipeline: LocalRAGPipeline,
    client: Any,
    query: dict[str, Any],
    mode: str,
) -> dict[str, Any]:
    retrieval_started = time.perf_counter()
    chunks = pipeline.retrieve(query["text"], n_results=N_RESULTS)
    retrieval_ms = (time.perf_counter() - retrieval_started) * 1000

    context_started = time.perf_counter()
    context = pipeline.build_context(chunks)
    context_ms = (time.perf_counter() - context_started) * 1000
    user_message = (
        f"Context:\n{context}\n\n"
        f"Question: {query['text']}\nAnswer:"
    )

    generation_started = time.perf_counter()
    response = client.chat(
        model=pipeline.generation_model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_message},
        ],
        options={"temperature": 0, "seed": 42, "num_predict": pipeline.max_output_tokens},
        keep_alive="5m",
    )
    generation_wall_ms = (time.perf_counter() - generation_started) * 1000
    answer = response_content(response)

    end_to_end_ms = retrieval_ms + context_ms + generation_wall_ms
    return {
        "mode": mode,
        "qid": query["qid"],
        "query_lang": query["lang"],
        "target_lang": query["target_lang"],
        "cross_lingual": query["lang"] != query["target_lang"],
        "chunks": len(chunks),
        "retrieval_ms": round(retrieval_ms, 3),
        "context_ms": round(context_ms, 3),
        "generation_wall_ms": round(generation_wall_ms, 3),
        "end_to_end_ms": round(end_to_end_ms, 3),
        "ollama_total_ms": duration_ms(response_value(response, "total_duration")),
        "ollama_load_ms": duration_ms(response_value(response, "load_duration")),
        "prompt_eval_count": response_value(response, "prompt_eval_count"),
        "prompt_eval_ms": duration_ms(response_value(response, "prompt_eval_duration")),
        "eval_count": response_value(response, "eval_count"),
        "eval_ms": duration_ms(response_value(response, "eval_duration")),
        "answer_sha256": hashlib.sha256(answer.encode("utf-8")).hexdigest(),
        "answer_chars": len(answer),
        "answer_excerpt": compact_excerpt(answer),
    }


def mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def stage_summary(rows: list[dict[str, Any]], prefix: str, field: str) -> dict[str, float]:
    values = [float(row[field]) for row in rows]
    return {
        f"{prefix}_mean_ms": round(mean(values), 3),
        f"{prefix}_p50_ms": round(percentile(values, 0.5), 3),
        f"{prefix}_p95_ms": round(percentile(values, 0.95), 3),
    }


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    warm = [row for row in rows if row["mode"] == "warm"]
    cold = next((row for row in rows if row["mode"] == "cold"), None)
    summary: dict[str, Any] = {
        "warm_queries": len(warm),
        "cold_probe": cold["qid"] if cold else "",
        "cold_load_ms": cold["ollama_load_ms"] if cold else 0.0,
        "cold_end_to_end_ms": cold["end_to_end_ms"] if cold else 0.0,
        "prompt_tokens_mean": round(mean([float(row["prompt_eval_count"]) for row in warm]), 3),
        "output_tokens_mean": round(mean([float(row["eval_count"]) for row in warm]), 3),
    }
    for prefix, field in [
        ("retrieval", "retrieval_ms"),
        ("prompt_eval", "prompt_eval_ms"),
        ("output_eval", "eval_ms"),
        ("generation", "generation_wall_ms"),
        ("end_to_end", "end_to_end_ms"),
    ]:
        summary.update(stage_summary(warm, prefix, field))
    return summary


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--corpus", type=Path, default=ROOT / "data" / "corpus.jsonl")
    parser.add_argument("--queries", type=Path, default=ROOT / "data" / "gold_queries.jsonl")
    parser.add_argument("--output", type=Path, default=ROOT / "artifacts" / "generation")
    args = parser.parse_args()

    import ollama
    import psutil

    documents = load_jsonl(args.corpus)
    queries = load_jsonl(args.queries)
    client = ollama.Client(host=OLLAMA_HOST, timeout=300)
    client.generate(model=DEFAULT_GENERATION_MODEL, prompt="", keep_alive=0)

    rows: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        pipeline = LocalRAGPipeline(
            persist_dir=tmpdir,
            embedding_model=EMBEDDING_MODEL,
            generation_model=DEFAULT_GENERATION_MODEL,
            ollama_host=OLLAMA_HOST,
            chunk_size=CHUNK_SIZE,
            overlap=OVERLAP,
        )
        for document in documents:
            pipeline.upsert_document(
                document["source_id"],
                document["text"],
                title=document["title"],
                metadata={"lang": document["lang"], "pair_id": document["pair_id"]},
            )

        rows.append(measure_query(pipeline, client, queries[0], "cold"))
        print("measured cold probe q001", flush=True)
        for query in queries:
            rows.append(measure_query(pipeline, client, query, "warm"))
            print(f"measured warm probe {query['qid']}", flush=True)
        pipeline.close()

    summary = summarize(rows)
    write_csv(args.output / "generation-latency-per-query.csv", rows)
    write_csv(args.output / "generation-latency-summary.csv", [summary])
    metadata = {
        "embedding_model": EMBEDDING_MODEL,
        "generation_model": DEFAULT_GENERATION_MODEL,
        "chunk_size": CHUNK_SIZE,
        "overlap": OVERLAP,
        "n_results": N_RESULTS,
        "ollama_host": OLLAMA_HOST,
        "generation_options": {"temperature": 0, "seed": 42, "num_predict": DEFAULT_MAX_OUTPUT_TOKENS},
        "keep_alive": "5m",
        "method": "one explicit cold probe after unloading the model, then the same 30 gold queries warm",
        "quality_scope": "latency and token telemetry only; answer quality is not evaluated",
        "hardware": {
            "platform": platform.platform(),
            "machine": platform.machine(),
            "logicalCpuCount": os.cpu_count(),
            "totalMemoryGb": round(psutil.virtual_memory().total / 1024**3, 2),
            "nvidiaGpu": nvidia_gpu(),
        },
        "ollama_ps_after_run": ollama_ps(),
    }
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "generation-latency-metadata.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {len(rows)} generation latency rows; warm end-to-end mean {summary['end_to_end_mean_ms']} ms")


if __name__ == "__main__":
    main()
