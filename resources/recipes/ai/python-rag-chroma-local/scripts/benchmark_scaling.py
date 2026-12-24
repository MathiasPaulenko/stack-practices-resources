"""Benchmark ChromaDB memory, disk use, ingest time and query latency at scale.

Each corpus size runs in a fresh Python subprocess because HNSW memory is process
state. Vectors are synthetic neighbors of real MiniLM embeddings: enough structure
for a realistic local workload without spending the benchmark budget on encoding.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SIZES = [1000, 5000, 10000, 20000, 50000]
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"


def percentile(values: list[float], fraction: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, round((len(ordered) - 1) * fraction))
    return ordered[index]


def directory_bytes(path: Path) -> int:
    return sum(item.stat().st_size for item in path.rglob("*") if item.is_file())


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def run_child(args: argparse.Namespace) -> dict[str, Any]:
    import chromadb
    import numpy as np
    import psutil

    process = psutil.Process()
    data = np.load(args.matrix)
    base = data["base"].astype("float32")
    queries = data["queries"].astype("float32")
    rng = np.random.default_rng(args.seed)

    workdir = Path(args.workdir)
    client = chromadb.PersistentClient(path=str(workdir))
    collection = client.get_or_create_collection(
        name="scaling-benchmark",
        metadata={"hnsw:space": "cosine"},
    )
    baseline_rss = process.memory_info().rss

    insert_started = time.perf_counter()
    batch_size = 1000
    dimensions = int(base.shape[1])
    for offset in range(0, args.vectors, batch_size):
        count = min(batch_size, args.vectors - offset)
        indices = (np.arange(offset, offset + count) + rng.integers(0, base.shape[0])) % base.shape[0]
        vectors = base[indices] + rng.normal(0.0, args.noise, size=(count, dimensions)).astype("float32")
        vectors /= np.linalg.norm(vectors, axis=1, keepdims=True)
        collection.add(
            ids=[f"scale-{index:06d}" for index in range(offset, offset + count)],
            embeddings=vectors.tolist(),
            documents=[f"Synthetic scaling document {index}" for index in range(offset, offset + count)],
        )
    ingest_seconds = time.perf_counter() - insert_started
    rss_after_add = process.memory_info().rss

    query_rng = np.random.default_rng(args.seed + 1)
    query_vectors = []
    for index in range(35):
        base_query = queries[index % len(queries)].copy()
        base_query += query_rng.normal(0.0, args.noise, size=dimensions).astype("float32")
        base_query /= np.linalg.norm(base_query)
        query_vectors.append(base_query.astype("float32"))

    for vector in query_vectors[:5]:
        collection.query(query_embeddings=[vector.tolist()], n_results=5)

    latencies_ms = []
    for vector in query_vectors[5:]:
        started = time.perf_counter()
        collection.query(query_embeddings=[vector.tolist()], n_results=5)
        latencies_ms.append((time.perf_counter() - started) * 1000)

    rss_after_queries = process.memory_info().rss
    disk_before_delete = directory_bytes(workdir)
    ids_to_delete = [f"scale-{index:06d}" for index in range(0, args.vectors, 2)]
    collection.delete(ids=ids_to_delete)
    rss_after_delete = process.memory_info().rss
    disk_after_delete = directory_bytes(workdir)

    result = {
        "vectors": args.vectors,
        "dimensions": dimensions,
        "ingest_seconds": round(ingest_seconds, 3),
        "baseline_rss_mib": round(baseline_rss / 1024 / 1024, 2),
        "rss_after_add_mib": round(rss_after_add / 1024 / 1024, 2),
        "rss_delta_after_add_mib": round((rss_after_add - baseline_rss) / 1024 / 1024, 2),
        "rss_after_queries_mib": round(rss_after_queries / 1024 / 1024, 2),
        "rss_after_delete_mib": round(rss_after_delete / 1024 / 1024, 2),
        "rss_reclaimed_by_delete_mib": round((rss_after_queries - rss_after_delete) / 1024 / 1024, 2),
        "disk_before_delete_mib": round(disk_before_delete / 1024 / 1024, 2),
        "disk_after_delete_mib": round(disk_after_delete / 1024 / 1024, 2),
        "query_count": len(latencies_ms),
        "query_mean_ms": round(statistics.mean(latencies_ms), 3),
        "query_p50_ms": round(percentile(latencies_ms, 0.50), 3),
        "query_p95_ms": round(percentile(latencies_ms, 0.95), 3),
    }
    Path(args.output).write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return result


def embed_base_matrix(corpus: Path, queries_path: Path, output: Path) -> None:
    import numpy as np
    from sentence_transformers import SentenceTransformer

    documents = load_jsonl(corpus)
    queries = load_jsonl(queries_path)
    texts = [row["text"] for row in documents] + [row["text"] for row in queries]
    model = SentenceTransformer(EMBEDDING_MODEL, device="cpu")
    matrix = model.encode(texts, batch_size=16, normalize_embeddings=True, show_progress_bar=False)
    matrix = np.asarray(matrix, dtype="float32")
    np.savez_compressed(output, base=matrix, queries=matrix[-len(queries):])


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
    parser.add_argument("--output", type=Path, default=ROOT / "artifacts" / "scaling")
    parser.add_argument("--sizes", nargs="*", type=int, default=DEFAULT_SIZES)
    parser.add_argument("--seed", type=int, default=170170)
    parser.add_argument("--noise", type=float, default=0.035)

    child = argparse.ArgumentParser(add_help=False)
    child.add_argument("--child", action="store_true")
    known, remaining = child.parse_known_args()
    if known.child:
        child_parser = argparse.ArgumentParser()
        child_parser.add_argument("--child", action="store_true")
        child_parser.add_argument("--matrix", type=Path, required=True)
        child_parser.add_argument("--workdir", type=Path, required=True)
        child_parser.add_argument("--output", type=Path, required=True)
        child_parser.add_argument("--vectors", type=int, required=True)
        child_parser.add_argument("--seed", type=int, required=True)
        child_parser.add_argument("--noise", type=float, required=True)
        run_child(child_parser.parse_args())
        return

    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    rows = []
    raw_dir = args.output / "raw"
    raw_dir.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="rag-scale-") as tmp:
        tmpdir = Path(tmp)
        matrix = tmpdir / "base-matrix.npz"
        print("embedding the real seed corpus once", flush=True)
        embed_base_matrix(args.corpus, args.queries, matrix)

        for size in args.sizes:
            workdir = tmpdir / f"chroma-{size}"
            result_path = raw_dir / f"scaling-{size}.json"
            command = [
                sys.executable,
                str(Path(__file__).resolve()),
                "--child",
                "--matrix",
                str(matrix),
                "--workdir",
                str(workdir),
                "--output",
                str(result_path),
                "--vectors",
                str(size),
                "--seed",
                str(args.seed),
                "--noise",
                str(args.noise),
            ]
            print(f"benchmarking {size} vectors in a fresh process", flush=True)
            completed = subprocess.run(command, capture_output=True, text=True, check=False)
            if completed.returncode != 0:
                print(completed.stdout)
                print(completed.stderr)
                raise RuntimeError(f"scaling child failed for {size} vectors")
            rows.append(json.loads(result_path.read_text(encoding="utf-8")))
            shutil.rmtree(workdir, ignore_errors=True)

    write_csv(args.output / "scaling-summary.csv", rows)
    (args.output / "scaling-summary.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {len(rows)} scaling rows")


if __name__ == "__main__":
    main()
