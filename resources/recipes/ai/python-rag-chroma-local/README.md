# Local RAG Pipeline with ChromaDB and Sentence Transformers

Reproducible companion code for the StackPractices recipe
[Local RAG Pipeline with ChromaDB and Sentence Transformers](https://stackpractices.com/recipes/python-rag-chroma-local/).

The repository has two halves: a small production-shaped pipeline (`local_rag.py`) and the evidence pack used by the article. The evidence pack measures retrieval over a frozen bilingual corpus, benchmarks ChromaDB scaling without requiring an LLM, and measures Ollama generation latency as a separate hardware-dependent experiment. Retrieval quality does not depend on the generation path.

## Layout

| Path | Purpose |
| --- | --- |
| `local_rag.py` | Persistent ChromaDB pipeline with stable chunk IDs, safe document replacement, embedding-model compatibility checks and local Ollama generation |
| `tests/` | Twenty-two pytest cases covering the pipeline, the verbatim page example and consistency of the derived evidence artifacts |
| `examples/` | Verbatim page usage example, runnable quickstart, update-semantics demo, mismatch guards and environment check |
| `data/corpus.jsonl` | Frozen corpus: 20 paired StackPractices recipes, EN and ES variants, 40 documents total |
| `data/gold_queries.jsonl` | Thirty labeled queries with expected pair, query language and target language |
| `scripts/evaluate_retrieval.py` | Chunking × embedding-model evaluation; writes per-query and aggregate CSVs |
| `scripts/benchmark_scaling.py` | Memory, disk, ingest-time and query-latency benchmark at 1k–50k vectors |
| `scripts/benchmark_reranker.py` | Measures whether multilingual cross-encoder reranking improves the 800/100 configuration |
| `scripts/analyze_reranker_shift.py` | Derives query-level rank movement and target-language MRR changes from the reranker rows |
| `scripts/benchmark_generation_latency.py` | Measures cold and warm end-to-end latency with Ollama generation, bounded to 256 output tokens |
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
python scripts/analyze_reranker_shift.py
python scripts/benchmark_generation_latency.py  # requires Ollama and qwen2.5:0.5b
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
- Reranking improved target hit@5 but not target-language ordering: target-language MRR fell from 0.758 to 0.707 with MiniLM and from 0.801 to 0.753 with `bge-m3`, because correct targets were often demoted inside the top five.
- With `bge-m3` retrieval and `qwen2.5:0.5b` capped at 256 output tokens, warm end-to-end latency averaged 217 ms (p95 512 ms) on an RTX 5070 Ti; the explicit cold probe cost 1.62 s, dominated by model load. That generation benchmark measures latency only, not answer quality.

## What is checked

- Chunk boundaries, overlap validation and deterministic stable IDs.
- Content fingerprints across text, title, metadata, chunking parameters and versioned collection names.
- Updating a shrunken document without orphan chunks and deleting every chunk for one source.
- Adaptation of a plain embedding callable to the Chroma 1.x interface.
- Re-ingesting identical content as a no-op.
- Persistence across `PersistentClient` instances.
- Embedding-model and embedding-dimension mismatch detection.
- Metadata filtering, normalized retrieval rows and context formatting.
- Ollama request construction with a stubbed client, including deterministic seed and bounded output tokens.
- The verbatim page usage example end to end with real MiniLM embeddings.
- Consistency between raw evidence rows, derived reranker outcomes, generation latency totals and the published SVG dimensions.

`rag_pipeline.py` is only a compatibility import shim for the original filename. New code should import `local_rag` directly.
