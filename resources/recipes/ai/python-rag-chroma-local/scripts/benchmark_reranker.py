"""Measure whether cross-encoder reranking pays for itself on the frozen corpus."""

from __future__ import annotations

import argparse
import csv
import gc
import json
import statistics
import sys
import tempfile
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from local_rag import LocalRAGPipeline  # noqa: E402
from scripts.evaluate_retrieval import load_jsonl, percentile, split_source_id  # noqa: E402

EMBEDDING_MODELS = [
    "sentence-transformers/all-MiniLM-L6-v2",
    "BAAI/bge-m3",
]
RERANKER_MODEL = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"
CHUNK_SIZE = 800
OVERLAP = 100
CANDIDATES = 20


def score_rows(
    query: dict[str, Any],
    retrieved: list[dict[str, Any]],
    embedding_model: str,
    mode: str,
    total_ms: float,
    rerank_ms: float,
) -> dict[str, Any]:
    pair_hits = []
    target_hits = []
    for rank, row in enumerate(retrieved[:5], start=1):
        pair_id, lang = split_source_id(row["metadata"]["source_id"])
        if pair_id == query["expected_pair"]:
            pair_hits.append(rank)
            if lang == query["target_lang"]:
                target_hits.append(rank)
    rank_pair = min(pair_hits) if pair_hits else 0
    rank_target = min(target_hits) if target_hits else 0
    return {
        "embedding_model": embedding_model,
        "mode": mode,
        "qid": query["qid"],
        "query_lang": query["lang"],
        "target_lang": query["target_lang"],
        "cross_lingual": query["lang"] != query["target_lang"],
        "expected_pair": query["expected_pair"],
        "rank_pair": rank_pair,
        "hit1": int(0 < rank_pair <= 1),
        "hit5": int(0 < rank_pair <= 5),
        "mrr": 1 / rank_pair if rank_pair else 0,
        "rank_target": rank_target,
        "target_hit5": int(0 < rank_target <= 5),
        "total_ms": round(total_ms, 3),
        "rerank_ms": round(rerank_ms, 3),
    }


def summarize(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        groups[(row["embedding_model"], row["mode"])].append(row)
    output = []
    for (model, mode), items in sorted(groups.items()):
        cross = [row for row in items if row["cross_lingual"]]
        output.append(
            {
                "embedding_model": model,
                "mode": mode,
                "queries": len(items),
                "hit1": round(statistics.mean(row["hit1"] for row in items), 4),
                "hit5": round(statistics.mean(row["hit5"] for row in items), 4),
                "mrr": round(statistics.mean(row["mrr"] for row in items), 4),
                "target_hit5": round(statistics.mean(row["target_hit5"] for row in items), 4),
                "cross_target_hit5": round(statistics.mean(row["target_hit5"] for row in cross), 4),
                "total_mean_ms": round(statistics.mean(row["total_ms"] for row in items), 3),
                "total_p50_ms": round(percentile([row["total_ms"] for row in items], 0.5), 3),
                "total_p95_ms": round(percentile([row["total_ms"] for row in items], 0.95), 3),
                "rerank_mean_ms": round(statistics.mean(row["rerank_ms"] for row in items), 3),
            }
        )
    return output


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
    parser.add_argument("--output", type=Path, default=ROOT / "artifacts" / "reranker")
    args = parser.parse_args()

    from sentence_transformers import CrossEncoder

    documents = load_jsonl(args.corpus)
    queries = load_jsonl(args.queries)
    reranker = CrossEncoder(RERANKER_MODEL, device="cpu")
    all_rows: list[dict[str, Any]] = []

    for embedding_model in EMBEDDING_MODELS:
        print(f"benchmarking reranker over {embedding_model}", flush=True)
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
            pipeline = LocalRAGPipeline(
                persist_dir=tmpdir,
                embedding_model=embedding_model,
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

            for query in queries:
                started = time.perf_counter()
                candidates = pipeline.retrieve(query["text"], n_results=CANDIDATES)
                vector_ms = (time.perf_counter() - started) * 1000
                all_rows.append(
                    score_rows(query, candidates, embedding_model, "vector", vector_ms, 0.0)
                )

                rerank_started = time.perf_counter()
                scores = reranker.predict([(query["text"], row["text"]) for row in candidates])
                ranked = [row for row, _ in sorted(zip(candidates, scores), key=lambda item: item[1], reverse=True)]
                rerank_ms = (time.perf_counter() - rerank_started) * 1000
                all_rows.append(
                    score_rows(
                        query,
                        ranked,
                        embedding_model,
                        "vector+cross-encoder",
                        vector_ms + rerank_ms,
                        rerank_ms,
                    )
                )
            pipeline.close()
            del pipeline
            gc.collect()

    summary = summarize(all_rows)
    write_csv(args.output / "reranker-per-query.csv", all_rows)
    write_csv(args.output / "reranker-summary.csv", summary)
    metadata = {
        "reranker_model": RERANKER_MODEL,
        "chunk_size": CHUNK_SIZE,
        "overlap": OVERLAP,
        "candidates": CANDIDATES,
    }
    (args.output / "reranker-metadata.json").write_text(
        json.dumps(metadata, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {len(all_rows)} query rows and {len(summary)} summary rows")


if __name__ == "__main__":
    main()
