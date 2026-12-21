# Docker Multi-Stage Build Optimization — Companion Files

Runnable Dockerfiles and benchmark scripts for the recipe on
[stackpractices.com](https://stackpractices.com/recipes/docker-multi-stage-build-optimization/).

## What is here

- `Dockerfile.node` — Node.js dependency-first build with esbuild, production-only `node_modules`, non-root runtime, and npm cache mounts.
- `Dockerfile.python` — Python dependencies installed with `pip --target`, copied into a slim runtime without venv symlink breakage.
- `Dockerfile.go-optimized` — static Go binary on `scratch`, including CA certificates, numeric non-root UID, and `-buildvcs=false`. The suffix avoids the `Dockerfile.go` trap: inside the build context, Go would treat that filename as source.
- `Dockerfile.java` — Gradle dependency resolution before source copy, Spring Boot jar, and a small Temurin JRE runtime with a created user.
- `benchmarks/` — baseline, naive, ordered, and cache-mount variants plus the measurement script and versioned results.
- `failure-receipts/` — captured outputs for the runtime/build failures discussed in the recipe.
- `verify-size.sh` — quick Go smoke comparison; the full matrix is produced by the Python benchmark script.
- `extras/` — tangential examples (test stages, multi-architecture, Rust, and a standalone cache-mount illustration) that are not part of the measured matrix.

The page shows the four root Dockerfiles byte-for-byte. The benchmark script uses those same files for the `cachemount` rows rather than copies rewritten for the article.

## Run one optimized image

```bash
docker build -f Dockerfile.go-optimized -t msopt:go-optimized .
docker run --rm -p 8080:8080 msopt:go-optimized
```

Then request `/` on the mapped port. Equivalent files exist for Node (`3000`), Python (`8000`), and Java (`8080`), but each one needs its own project files from this directory.

## Reproduce the matrix

```bash
python benchmarks/measure_builds.py --clean-cache-mounts
```

The script:

1. Uses a dedicated `docker-container` buildx builder named `stackp-msopt-bench`; it does not prune your normal Docker builder cache.
2. Prewarms the base images so cold timings measure project work rather than first-time image pulls.
3. Builds four variants per runtime: single-stage baseline, badly ordered multi-stage, dependency-first multi-stage with `.dockerignore`, and the root cache-mount Dockerfile.
4. Measures image bytes, compressed build-context transfer, cold build time, rebuild after a source-only edit, and rebuild after a dependency-manifest edit.
5. Runs every image and checks that the demo service returns `ok`.
6. Writes `benchmarks/results/build-matrix.json`, `build-matrix.csv`, and `image-inventory.txt`.

Every context receives deterministic synthetic repository noise: a 12 MiB fake `.git` pack and 1 MiB of coverage output. That is deliberate. It makes the cost of a missing `.dockerignore` visible without committing binary junk to the repository.

Each run also writes a unique `benchmark-run-salt.txt` into the context. Without it, the deterministic fixture produces byte-identical contexts across runs and BuildKit's content-addressed cache silently turns a second run's rebuilds into no-ops — the timings would measure cache reuse, not work. The salt is a few bytes; it does not change image sizes and it never reaches the final images.

Useful subsets while iterating:

```bash
python benchmarks/measure_builds.py --languages go --clean-cache-mounts
python benchmarks/measure_builds.py --languages node --variants baseline cachemount
```

`--clean` recreates the dedicated builder completely. You normally do not need it; `--clean-cache-mounts` removes only cache-mount records inside the dedicated builder before a measurement run.

## Render the charts

```bash
python benchmarks/render_size_chart.py
python benchmarks/render_rebuild_chart.py
```

Both read `benchmarks/results/build-matrix.json` and regenerate the English and Spanish SVGs in desktop and mobile sizes: `build-size-context*.svg` for image size and build context, `build-rebuild-times*.svg` for the rebuild timings. The measurement date shown in the SVG footer comes from the dataset, not from the renderer's current date.

## Capture the rebuild logs

```bash
python benchmarks/capture_rebuild_logs.py
```

This reruns the naive and dependency-first builds for each runtime and writes two logs per variant to `benchmarks/results/rebuild-excerpts/`: the cold build, whose `transferring context` lines are the provenance of the contextBytes column, and the source-edit rebuild, which shows whether the dependency step comes back as `CACHED` or runs again. The script aborts if an ordered excerpt does not show a cached dependency step or a naive excerpt does, so the excerpts cannot silently stop discriminating. It does not modify `build-matrix.json`.

## Reproduce the failure receipts

```bash
python benchmarks/reproduce_failures.py
```

This builds small fixtures and captures the exact failure output for:

- `USER temurin` on `eclipse-temurin:21-jre-alpine`, where that account does not exist.
- Copying a Python venv into distroless, where the venv interpreter symlink points back to the builder image.
- Running a dynamically linked Go binary on `scratch`.
- Letting Go stamp VCS data after copying corrupted `.git` metadata into the builder, without `-buildvcs=false`.

The generated text files are written to `failure-receipts/`.
