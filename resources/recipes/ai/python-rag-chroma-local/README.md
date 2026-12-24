# Local RAG Pipeline with ChromaDB and Sentence Transformers

Reproducible companion code for the StackPractices recipe
[Local RAG Pipeline with ChromaDB and Sentence Transformers](https://stackpractices.com/recipes/python-rag-chroma-local/).

The repository has two halves: a small production-shaped pipeline (`local_rag.py`) and the evidence pack used by the article. The evidence pack measures retrieval over a frozen bilingual corpus and benchmarks ChromaDB scaling without requiring an LLM. Ollama generation is available as a smoke path, but it is not part of the measured retrieval results.

## Layout

| Path | Purpose |
| --- | --- |
| `local_rag.py` | Persistent ChromaDB pipeline with stable chunk IDs, safe document replacement, embedding-model compatibility checks and local Ollama generation |
| `tests/test_local_rag.py` | Seventeen pytest cases covering chunking, updates, deletion, persistence, compatibility failures, filtering, generation plumbing and the verbatim page example |
| `examples/` | Verbatim page usage example, runnable quickstart, update-semantics demo, mismatch guards and environment check |
| `data/corpus.jsonl` | Frozen corpus: 20 paired StackPractices recipes, EN and ES variants, 40 documents total |
| `data/gold_queries.jsonl` | Thirty labeled queries with expected pair, query language and target language |
| `scripts/evaluate_retrieval.py` | Chunking × embedding-model evaluation; writes per-query and aggregate CSVs |
| `scripts/benchmark_scaling.py` | Memory, disk, ingest-time and query-latency benchmark at 1k–50k vectors |
| `scripts/benchmark_reranker.py` | Measures whether multilingual cross-encoder reranking improves the 800/100 configuration |
| `scripts/generate_visuals.py` | Regenerates the bilingual SVG charts from the measured CSVs |
| `scripts/write_manifest.py` | Writes package versions, hardware, model revisions and file hashes |
| `artifacts/` | Measured outputs used in the recipe |

## Run it

Requirements: Python 3.12+ and at least 3 GB of free disk space for the embedding models. The `BAAI/bge-m3` PyTorch checkpoint alone is about 2.27 GB, and the multilingual cross-encoder adds about 470 MB. Windows cache layouts without symlink support can use roughly twice that space. Retrieval itself does not require Ollama.

```bash
pip install -r requirements.txt
python -m pytest tests -q
python examples/quickstart.py
```

For the optional generation path, start Ollama and pull the small model first:

```bash
ollama pull qwen2.5:0.5b
python examples/quickstart.py --generate
```

Check the local installation before debugging quality or model availability:

```bash
python examples/check_environment.py
```

## Reproduce the evidence

```bash
python scripts/evaluate_retrieval.py
python scripts/benchmark_scaling.py
python scripts/benchmark_reranker.py
python scripts/generate_visuals.py
python scripts/write_manifest.py
```

The first evaluation run downloads the embedding models. Exact timings depend on hardware; the checked-in `artifacts/run-manifest.json` records the machine, package versions, model revisions and input hashes for the published run.

## Measured highlights from the published run

- Pair-level `hit@5` saturated at 30/30 for every chunking configuration and both embedding models on this small corpus. That metric alone cannot choose a chunk size here.
- The harder target-language metric separated the configurations. With 800/100-character chunks, `bge-m3` reached 30/30 target hits and 8/8 cross-language target hits; MiniLM reached 26/30 and 4/8.
- The quality difference had a cost: in the 800/100 configuration, mean query time was 6.3 ms with MiniLM versus 85.4 ms with `bge-m3`, because query embedding inference is included.
- Multilingual cross-encoder reranking repaired part of MiniLM's target-language gap (26/30 to 28/30 target hits, 4/8 to 6/8 cross-language hits) but raised mean total query time from 9.2 ms to 317.2 ms. With `bge-m3` it added about 351 ms per query and no measured quality gain.
- `scripts/benchmark_scaling.py` measures the vector store separately in a fresh process per corpus size, including the memory retained after deleting half the vectors.

## What is checked

- Chunk boundaries, overlap validation and deterministic stable IDs.
- Content fingerprints across text, title, metadata, chunking parameters and versioned collection names.
- Updating a shrunken document without orphan chunks and deleting every chunk for one source.
- Adaptation of a plain embedding callable to the Chroma 1.x interface.
- Re-ingesting identical content as a no-op.
- Persistence across `PersistentClient` instances.
- Embedding-model and embedding-dimension mismatch detection.
- Metadata filtering, normalized retrieval rows and context formatting.
- Ollama request construction with a stubbed client.
- The verbatim page usage example end to end with real MiniLM embeddings.

`rag_pipeline.py` is only a compatibility import shim for the original filename. New code should import `local_rag` directly.
