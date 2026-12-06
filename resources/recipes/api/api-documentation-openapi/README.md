# OpenAPI version compatibility lab

Companion code for [OpenAPI 3.0 vs 3.1 vs 3.2: API docs that survive the toolchain](https://stackpractices.com/recipes/api-documentation-openapi/).

This is not a minimal Swagger UI quickstart. It is a reproducible fixture for checking what happens to one API contract when it crosses specification versions and tool categories: linting, browser rendering, code generation, and producer frameworks.

## What is included

- `fixtures/openapi-3.0.yaml`, `openapi-3.1.yaml`, `openapi-3.2.yaml` — the same Book Catalog API expressed in three OpenAPI dialects. The fixture uses bearer auth, API-key auth, RFC 7807 errors, pagination, binary upload/download, polymorphism, a deprecated operation, nullable fields, examples, and shared `$ref`s. The 3.2 version also uses nested tags, a `QUERY` operation, and `itemSchema` for server-sent events.
- `fixtures/book-api-v1.yaml`, `book-api-v2.yaml` — a contract evolution used to compare generated client breaking changes.
- `renderers/` — pinned Swagger UI 5.36.0, Redoc 3.3.0, and Scalar 1.87.0 HTML harnesses.
- `scripts/` — fixture generation, lint matrix, renderer smoke tests, SDK generation matrices, FastAPI export, SpringDoc verification, and result normalization.
- `java/` — a small Spring Boot/SpringDoc project that can be built with Maven and exposes `/v3/api-docs`.
- `results/` — the measured evidence snapshot: JSON/CSV matrices, logs, renderer screenshots, SDK patches, and SVG matrix assets.

## Reproduce the measured snapshot

Tested locally on 2026-12-06 with Node.js 26.13.1, Python 3.15.2, Docker 29.10.1, Redocly CLI 2.87.0, Spectral 6.17.1, FastAPI 0.165.2, SpringDoc 3.2.1, and OpenAPI Generator 7.28.0. The exact tool versions are pinned in the scripts.

```bash
cd resources/recipes/api/api-documentation-openapi
npm ci
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python scripts/generate_fixtures.py
python scripts/run_linter_matrix.py
python scripts/export_fastapi_openapi.py --output results/fastapi-openapi.json
node scripts/smoke_renderers.cjs
python scripts/build_matrix_assets.py
```

`node scripts/smoke_renderers.cjs` serves the fixture locally, opens each renderer in headless Chrome, checks whether the 3.2-only `QUERY` and SSE operations become visible, and writes `results/renderer-smoke.json` plus screenshots.

## Run the generator matrix

The generator scripts expect a Linux-style shell, Java, Maven, and enough disk space for the OpenAPI Generator jar. Docker is the easiest way to reproduce them on Windows or macOS. On Windows Git Bash, prefix each `docker run` with `MSYS_NO_PATHCONV=1` — otherwise MSYS rewrites `/workspace` into a Windows path and the container never starts:

```bash
docker run --rm \
  -v openapi-docs-m2:/root/.m2 \
  -v "$PWD:/workspace" \
  -w /workspace \
  maven:3.9.11-eclipse-temurin-17 \
  bash scripts/run_generator_matrix.sh

docker run --rm \
  -v openapi-docs-m2:/root/.m2 \
  -v "$PWD:/workspace" \
  -w /workspace \
  maven:3.9.11-eclipse-temurin-17 \
  bash scripts/run_sdk_versioning_matrix.sh

python scripts/summarize_sdk_diffs.py
```

The first matrix writes `results/generator-matrix.csv`. In the measured snapshot, OpenAPI Generator 7.28.0 accepted the 3.0 fixture, generated clients for 3.1 while printing its beta-support warning, and failed before generation on the 3.2 fixture. The raw logs in `results/logs/` are the important part; do not treat a zero exit code as proof of full 3.1 semantics support.

## Measure what the 3.1 beta support actually ships

The 3.1 generation run exits 0 with a beta warning, so the interesting question is whether the generated client is the same client. The fidelity matrix generates TypeScript Axios, Python and Java clients from both the 3.0 and 3.1 fixtures and compares them construct by construct:

```bash
docker run --rm   -v openapi-docs-m2:/root/.m2   -v "$PWD:/workspace"   -w /workspace   maven:3.9.11-eclipse-temurin-17   bash scripts/run_client_fidelity_matrix.sh

python scripts/compare_client_fidelity.py
```

`results/client-fidelity.json` has the per-construct verdicts. In the measured snapshot the operation and model surfaces were identical and both TypeScript clients compiled under `tsc --strict` (see `results/logs/tsc-compile-check.log`), but the binary cover endpoints degraded from `File`/`bytes` to plain string typing in all three languages because the generator does not yet map 3.1 `contentEncoding: binary` to binary types. The generated clients live in `results/fidelity/` so the diff can be inspected directly.

## Verify the SpringDoc producer

```bash
docker run --rm \
  -v openapi-docs-m2:/root/.m2 \
  -v "$PWD:/workspace" \
  -w /workspace \
  maven:3.9.11-eclipse-temurin-17 \
  bash scripts/verify_springdoc.sh
```

The script builds the executable Spring Boot jar, starts it, saves the generated document to `results/springdoc-openapi.json`, and prints the emitted OpenAPI version. In the measured run SpringDoc emitted `3.1.0`. FastAPI 0.165.2 also emitted `3.1.0`; changing that top-level string to `3.2.0` would not add 3.2 features by itself.

## Inspect the evidence

- `results/compatibility-matrix.json` — normalized pass/partial/fail matrix.
- `results/producer-drift.json`: invariant checks for the FastAPI and SpringDoc producer outputs.
- `results/linter-matrix.json` and `results/logs/*redocly*`, `*spectral*` — lint evidence.
- `results/renderer-smoke.json` and `results/*-openapi-3.2.png` — renderer evidence.
- `results/generator-matrix.csv` and generator logs — parser/codegen evidence.
- `results/versioning-matrix.csv` and `results/diffs/*.patch` — v1/v2 SDK breaking-change evidence.
- `results/sdk-diff-summary.json` — compact count of added/removed generated lines.
- `results/openapi-version-toolchain-matrix*.svg` — publishable visual matrix generated from the JSON data.

## CI example

`github_actions_lint.yml` is a copy-ready workflow. Despite the historical filename, it validates more than linting: fixtures, both linters, renderer smoke tests, FastAPI export, SpringDoc verification, generator matrices, SDK diffs, and the matrix assets. Upload `results/` as an artifact rather than pasting logs into documentation.

## Notes and limits

- `openapi.yaml` is a convenience copy of `fixtures/openapi-3.1.yaml` for tools that expect a spec at the repository root.
- Generated SDK output directories are not kept in the repository. Regenerate them with the scripts above; the compact patches and summaries are retained as evidence.
- A renderer passing the smoke test means the fixture was visible in one headless Chrome run. It is not a certification of every OpenAPI feature.
- The fixture intentionally contains edge cases. Do not copy its deprecated operation, decimal-as-string migration, or 3.2-only operations into production without checking your consumers first.
