# Production Memoization — Companion Harness

Runnable probe matrix for [Production Memoization in Python, JavaScript, and Java](https://stackpractices.com/recipes/caching/).

The harness checks production memoization contracts that are easy to assert and easy to get wrong:

- key equality, keyword ordering, typed keys, object identity, and mutable keys
- mutation of cached values and defensive-copy isolation
- bounded memory retention
- logical TTL expiry versus physical cleanup
- coalescing of five concurrent misses into one load
- async failure behavior, rejected-promise retries, and recursive `computeIfAbsent`

It runs 25 semantic probes: 9 in Python, 8 in Node.js, and 8 in Java. They are correctness contracts. A separate copy-cost benchmark measures how defensive copying changes hit cost for deterministic JSON-like object graphs of about 1.2, 8.2, and 64.1 KiB. The benchmark is evidence for that scaling claim only; it is not a cross-runtime latency ranking.

## Requirements

- Python 3.11 or newer
- Node.js 20 or newer
- Java 17 or newer
- No Maven installation is required; use the included Maven wrapper
- No Redis or external service is required

## Run

```bash
python -m venv .venv
.venv\Scripts\activate      # Windows PowerShell/CMD
# source .venv/bin/activate  # macOS/Linux
pip install -r requirements.txt
npm install
python run_probes.py
python -m unittest test_probe_outputs.py
```

`run_probes.py` executes the runtime probes and the three copyable examples, refreshes the transcripts in `evidence/`, and merges the per-runtime JSON into `evidence/results.json` plus `evidence/results.csv`. It also runs the copy-cost benchmarks, writes `evidence/copy-cost.json` and `evidence/copy-cost.csv`, and renders the SVG charts. It exits nonzero if any probe, example, or benchmark fails. `test_probe_outputs.py` verifies the merged artifacts instead of relying on manually copied claims.

The measured run used Python 3.15.2 with cachetools 8.0.5, Node.js v26.13.1 with lru-cache 11.6.4, and Java 21.0.13.1 with Caffeine 3.3.1; the Java copy-cost benchmark used JMH 1.37. `methodology.measuredAt` is 2027-01-02. Regenerating the evidence keeps the existing measurement date only when the runtime and library versions still match the recorded methodology; if any of them changes, the runner stamps the new run with the current date.

## Files

| Path | Purpose |
| --- | --- |
| `run_probes.py` | Orchestrates all runtimes, examples, transcripts, JSON, and CSV output |
| `test_probe_outputs.py` | Oracle tests for the merged results and example transcripts |
| `python_probes.py` | Python key, mutation, memory, TTL, concurrency, and async probes |
| `node_probes.mjs` | JavaScript object-key, serialization, mutation, TTL, promise, and rejection probes |
| `src/main/java/stackpractices/memoization/MemoizationProbes.java` | Java equality, mutable-key/value, bounds, TTL, concurrency, and recursion probes |
| `benchmark_copy_cost.py` | Python defensive-copy timing benchmark |
| `benchmark_copy_cost.mjs` | JavaScript `structuredClone` timing benchmark |
| `src/main/java/stackpractices/memoization/CopyCostBenchmark.java` | Java object-graph copy benchmark using JMH |
| `render_copy_cost_svgs.py` | Generates the localized desktop/mobile SVG charts from the measured dataset |
| `examples/python_memoize_bounded.py` | Copyable bounded/coalescing Python memoizer |
| `examples/js_memoize_bounded.mjs` | Copyable bounded async JavaScript memoizer |
| `examples/BoundedMemoization.java` | Copyable immutable Caffeine memoization example |
| `examples/BoundedMemoizationContractTest.java` | Contract check proving the copyable Java example coalesces five concurrent callers |
| `evidence/*-output.txt` | Raw probe and example transcripts |
| `evidence/results.json` | Machine-readable methodology, expectations, observations, and details |
| `evidence/results.csv` | Flat probe matrix for review or spreadsheet import |
| `evidence/copy-cost.json` | Copy-cost methodology, environments, samples, medians, and payload sizes |
| `evidence/copy-cost.csv` | Flat copy-cost matrix for review or spreadsheet import |
| `evidence/memoization-copy-cost*.svg` | Localized desktop/mobile visualizations generated from `copy-cost.json` |
| `requirements.txt` | Python dependencies pinned for the measured run |
| `package.json` | Node.js dependency declaration |
| `pom.xml` | Java dependencies and exec configuration |
| `mvnw`, `mvnw.cmd`, `.mvn/` | Maven wrapper; `.mvn/maven.config` keeps the Maven cache inside this directory |

## Reading the evidence

The useful outputs are categorical: entry counts, loader counts, booleans, exception names, and cleanup sizes. A few examples from the measured matrix:

- `python-kwargs-order`: `functoolsEntries=2`; `cachetoolsHashkeyNormalized=True`
- `js-object-identity-key`: object identity produced separate keys, while stable serialization produced `loaderCalls=1`
- `java-mutable-key`: mutating key state made lookups with both the original reference and an equal object miss
- all three runtimes reduced five naive concurrent loads to one coalesced load
- TTL expiry hid values in all runtimes, while physical cleanup differed by runtime

The copy-cost dataset answers a narrower question: how the cost of a hit that clones its result changes as the cloned object graph grows. Treat the reference-hit series as a measurement floor, not as proof that returning a reference is literally free. The charts plot the median of seven samples with min-max whiskers and use an independent y scale per runtime, so they support comparing growth within each runtime rather than ranking Python, Node.js, and Java against each other. The dataset deliberately omits copy/reference ratios because dividing by that floor would produce misleadingly precise multiples.

Exact outputs can change in ordering or runtime version text if dependencies move. The oracle tests care about the semantic observations recorded in `evidence/results.json` and the scaling invariants in `evidence/copy-cost.json`; do not edit those files by hand.
