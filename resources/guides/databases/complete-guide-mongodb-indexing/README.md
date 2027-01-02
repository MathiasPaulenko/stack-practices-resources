# Complete Guide to MongoDB Indexing — Measured Lab

Companion evidence for:
<https://stackpractices.com/guides/complete-guide-mongodb-indexing/>

This repository does more than show index syntax. `mongodb_lab.py` starts a disposable MongoDB 8.0 container, seeds deterministic collections, runs planner experiments, measures write cost, exports the raw JSON/CSV outputs, renders the charts, and checks the result with pytest oracles.

## Requirements

- Docker with permission to pull and run `mongo:8.0`
- Python 3.11+
- No MongoDB server or mongosh installation is required for the Python lab

Install the Python dependencies:

```bash
python -m pip install -r requirements.txt
```

## Run everything

```bash
python run_all.py
```

A full run currently uses 80,000 orders for the ESR experiment and 100,000 inserts plus 50,000 indexed-field updates per write-benchmark round. It finishes with `all steps passed` when the lab and the output oracles pass.

Useful options while iterating:

```bash
python run_all.py --documents 10000 --rounds 1 --skip-tests
python -m pytest tests -q
```

The reduced command is only a smoke test. Do not compare its write timings with the canonical dataset because short runs are dominated by client and scheduler noise.

## What the canonical run measured

MongoDB `8.0.40`, Docker server `29.10.1`, measured on `2027-01-02` with seed `20270102`:

- ESR order reduced keys plus documents examined from `12,394` to `655` for the same paginated query; the no-index plan scanned `80,000` documents.
- A covered projection without `_id` examined `0` documents; adding `_id` made the same query fetch `4,500` documents.
- The partial index was used only when the filter guaranteed `status: "active"`; the non-guaranteeing email-only query used `COLLSCAN`.
- MongoDB rejected a compound multikey violation with error code `171`: `cannot index parallel arrays [categories] [tags]`.
- Hiding `status_lookup` changed the plan from `FETCH -> IXSCAN` to `COLLSCAN`; unhiding restored the indexed plan.
- TTL deletion lag measured `32.2` to `60.2` seconds across eight staggered expiry groups (median `46.2`s): every document waited for a sweeper pass instead of vanishing at its `expireAt`.
- Multikey index size scaled with array cardinality on identical collections: `11.5` bytes per document for one-element arrays, `46.3` for five, `165.1` for twenty. On the shared attributes corpus, the wildcard index cost `90.9` bytes per document against `7.4` for the targeted two-key compound.
- Indexed-field update throughput fell from `51,480` to `24,305` updates/s as secondary indexes increased from zero to six. Directional insert timings fell from `136,261` to `53,568` inserts/s, but low-index neighbors are noise-sensitive in this local harness. Index storage grew from `0.60` to `4.68` MB for the 100,000-document benchmark collection.

These numbers are shape evidence from one local Docker run, not production capacity planning. The dataset, medians, rounds, caveats, and raw per-round rows are versioned under `outputs/`.

## Files

| File | Purpose |
| --- | --- |
| `mongodb_lab.py` | Docker lifecycle, deterministic seeds, planner experiments, write benchmark |
| `run_all.py` | One-command reproduction: lab, charts, summaries, pytest oracles |
| `make_charts.py` | Localized desktop/mobile SVG charts derived only from measured outputs |
| `summarize_outputs.py` | Compact text excerpts used inline in the guide |
| `tests/test_output_contract.py` | Oracles for planner stages, coverage, partial behavior, multikey errors, hideIndex, TTL deletion lag, datasets, and charts |
| `indexes.js` | Copyable index creation patterns for a scratch MongoDB database |
| `explain_plan.js` | mongosh helper for reading nested explain stages and executionStats |
| `index_audit.js` | `$indexStats`, index sizes, and hide-before-drop commands |
| `workload-shape.example.json` | Example of the filter/sort/projection/limit shape to capture before choosing an index |
| `examples/` | Copyable standalone snippets for the ESR query, covered projection, partial-index predicate, and hide-before-drop rehearsal |
| `outputs/` | Canonical measured JSON, CSV, text excerpts, and SVG charts |

## Reproduction notes

- The MongoDB container is ephemeral, bound to localhost on a random free port, and removed when the run exits.
- `methodology.json` freezes the measurement date and software versions. It intentionally has no volatile `generatedAt` timestamp.
- Timings are medians of five rounds per configuration. They can differ on another machine; the planner-stage oracles are the stable part of the evidence.
- The write benchmark updates indexed fields by `_id`. That is deliberate: filtering updates by an unindexed field would measure collection scans rather than index maintenance.
- The TTL experiment polls every 2 seconds for up to 180 seconds while the monitor sweeps expired documents. It is the slowest experiment in the run; `--skip-ttl` skips it for faster iteration.
- SVG charts are generated in English and Spanish, desktop and mobile variants, from the same measured run.
