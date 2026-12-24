"""Measure retrieval quality on the frozen bilingual corpus.

The evaluation uses exact source IDs and writes one row per query plus aggregate CSV
and JSON summaries. It intentionally does not use an LLM: the measured surface is
embedding + chunking + vector retrieval.
"""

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

DEFAULT_MODELS = [
    "sentence-transformers/all-MiniLM-L6-v2",
    "BAAI/bge-m3",
]

CHUNK_CONFIGS = [
    {"id": "c300-o0", "chunk_size": 300, "overlap": 0},
    {"id": "c300-o60", "chunk_size": 300, "overlap": 60},
    {"id": "c500-o100", "chunk_size": 500, "overlap": 100},
    {"id": "c800-o100", "chunk_size": 800, "overlap": 100},
]


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def split_source_id(source_id: str) -> tuple[str, str]:
    pair_id, lang = source_id.rsplit("/", 1)
    return pair_id, lang


def percentile(values: list[float], fraction: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, round((len(ordered) - 1) * fraction))
    return ordered[index]


def evaluate_configuration(
    documents: list[dict[str, Any]],
    queries: list[dict[str, Any]],
    embedding_model: str,
    config: dict[str, Any],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    started = time.perf_counter()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        pipeline = LocalRAGPipeline(
            persist_dir=tmpdir,
            embedding_model=embedding_model,
            chunk_size=config["chunk_size"],
            overlap=config["overlap"],
        )
        ingest_started = time.perf_counter()
        chunk_count = 0
        for document in documents:
            result = pipeline.upsert_document(
                document["source_id"],
                document["text"],
                title=document["title"],
                metadata={"lang": document["lang"], "pair_id": document["pair_id"]},
            )
            chunk_count += result.chunks_written
        ingest_seconds = time.perf_counter() - ingest_started

        rows = []
        query_ms = []
        for query in queries:
            query_started = time.perf_counter()
            retrieved = pipeline.retrieve(query["text"], n_results=5)
            query_ms.append((time.perf_counter() - query_started) * 1000)

            pair_hits = []
            target_hits = []
            for rank, row in enumerate(retrieved, start=1):
                pair_id, lang = split_source_id(row["metadata"]["source_id"])
                if pair_id == query["expected_pair"]:
                    pair_hits.append(rank)
                    if lang == query["target_lang"]:
                        target_hits.append(rank)

            rank_pair = min(pair_hits) if pair_hits else 0
            rank_target = min(target_hits) if target_hits else 0
            top = retrieved[0] if retrieved else None
            top_pair, top_lang = split_source_id(top["metadata"]["source_id"]) if top else ("", "")
            rows.append(
                {
                    "embedding_model": embedding_model,
                    "config_id": config["id"],
                    "chunk_size": config["chunk_size"],
                    "overlap": config["overlap"],
                    "qid": query["qid"],
                    "query_lang": query["lang"],
                    "target_lang": query["target_lang"],
                    "cross_lingual": query["lang"] != query["target_lang"],
                    "expected_pair": query["expected_pair"],
                    "rank_pair": rank_pair,
                    "hit1": int(0 < rank_pair <= 1),
                    "hit3": int(0 < rank_pair <= 3),
                    "hit5": int(0 < rank_pair <= 5),
                    "mrr": 1 / rank_pair if rank_pair else 0,
                    "rank_target": rank_target,
                    "target_hit5": int(0 < rank_target <= 5),
                    "top1_pair": top_pair,
                    "top1_lang": top_lang,
                    "top1_query_lang_match": int(top_lang == query["lang"]),
                    "top1_distance": round(top["distance"], 6) if top else "",
                }
            )

        run_meta = {
            "documents": len(documents),
            "chunks": chunk_count,
            "ingest_seconds": round(ingest_seconds, 3),
            "query_mean_ms": round(statistics.mean(query_ms), 3),
            "query_p50_ms": round(percentile(query_ms, 0.50), 3),
            "query_p95_ms": round(percentile(query_ms, 0.95), 3),
            "wall_seconds": round(time.perf_counter() - started, 3),
        }
        pipeline.close()
        del pipeline
        gc.collect()
        return rows, run_meta


def summarize(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        groups[(row["embedding_model"], row["config_id"])].append(row)

    summaries = []
    for (model, config_id), items in sorted(groups.items()):
        first = items[0]
        same = [row for row in items if not row["cross_lingual"]]
        cross = [row for row in items if row["cross_lingual"]]
        summaries.append(
            {
                "embedding_model": model,
                "config_id": config_id,
                "chunk_size": first["chunk_size"],
                "overlap": first["overlap"],
                "queries": len(items),
                "hit1": round(statistics.mean(row["hit1"] for row in items), 4),
                "hit3": round(statistics.mean(row["hit3"] for row in items), 4),
                "hit5": round(statistics.mean(row["hit5"] for row in items), 4),
                "mrr": round(statistics.mean(row["mrr"] for row in items), 4),
                "target_hit5": round(statistics.mean(row["target_hit5"] for row in items), 4),
                "same_hit5": round(statistics.mean(row["hit5"] for row in same), 4) if same else "",
                "cross_target_hit5": round(statistics.mean(row["target_hit5"] for row in cross), 4) if cross else "",
                "query_lang_top1_rate": round(statistics.mean(row["top1_query_lang_match"] for row in items), 4),
            }
        )
    return summaries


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
    parser.add_argument("--output", type=Path, default=ROOT / "artifacts" / "retrieval")
    parser.add_argument("--models", nargs="*", default=DEFAULT_MODELS)
    args = parser.parse_args()

    documents = load_jsonl(args.corpus)
    queries = load_jsonl(args.queries)
    all_rows: list[dict[str, Any]] = []
    run_metadata: dict[str, Any] = {}

    for model in args.models:
        for config in CHUNK_CONFIGS:
            print(f"evaluating {model} / {config['id']}", flush=True)
            rows, run_meta = evaluate_configuration(documents, queries, model, config)
            all_rows.extend(rows)
            run_metadata[f"{model}|{config['id']}"] = run_meta

    summary = summarize(all_rows)
    args.output.mkdir(parents=True, exist_ok=True)
    write_csv(args.output / "retrieval-per-query.csv", all_rows)
    write_csv(args.output / "retrieval-summary.csv", summary)
    (args.output / "retrieval-run-metadata.json").write_text(
        json.dumps(run_metadata, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {len(all_rows)} query rows and {len(summary)} summary rows")


if __name__ == "__main__":
    main()
