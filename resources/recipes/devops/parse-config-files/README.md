# Parse Config Files — validation lab

Reproducible companion for the StackPractices recipe on startup configuration validation. It runs the same YAML/JSON fixtures through Python/Pydantic, JavaScript/Zod, Java/Jackson+Jakarta Validation, and Go/yaml.v3, then stores the raw output in `results/`.

The point is not to benchmark speed. The lab measures behavior: coercion, unknown keys, missing fields, accumulated errors, machine-readable line information, and exit codes.

## Layout

- `fixtures/config.valid.yaml` and `config.valid.json`: equivalent valid configuration.
- `fixtures/config.broken.yaml`: one file combining type drift, invalid enum values, a missing field, and a short password.
- `fixtures/probe.unknown.yaml`: typo/unknown-key probe.
- `fixtures/probe.semantic.yaml`: schema errors without YAML type-drift noise.
- `fixtures/config.base.yaml` + `config.prod.yaml`: layering and environment-substitution example.
- `fixtures/config.empty.yaml`: empty overlay used when rendering errors for the broken fixture.
- `validators/`: equivalent validators for Python, Node.js, Java, and Go.
- `scripts/run_experiment.py`: runs the matrix and writes `results/runs.json` plus one transcript per run.
- `scripts/build_matrix.py`: regenerates `results/matrix.json` and the SVG heatmaps.
- `scripts/build_provenance.py`: regenerates `results/config-merge-trace.json` and the merge-provenance SVGs.

## Run it

Python dependencies:

```bash
python -m pip install -r validators/python/requirements.txt
```

Node dependencies:

```bash
cd validators/node
npm ci
cd ../../
```

Java and Go run in pinned Docker images, so local JDK/Go installs are not required. Docker must be running.

```bash
python scripts/run_experiment.py
python scripts/build_matrix.py
python scripts/build_provenance.py
```

The experiment used these versions on 2026-12-08: Python 3.15.2, Pydantic 2.14.3, PyYAML 6.0.3, Node.js 26.13.1, Zod from `validators/node/package-lock.json`, `maven:3.9.11-eclipse-temurin-17`, Jackson 2.18.2, Hibernate Validator 8.0.1.Final, `golang:1.25-alpine`, and yaml.v3 3.0.1.

## Worked pipeline example

Validate the layered base/production configuration after resolving the secret placeholder:

```bash
DB_PASSWORD=dev-only-password \
python validators/python/config_pipeline.py fixtures/config.base.yaml fixtures/config.prod.yaml
```

Expected result: `database.host` becomes `db.internal`, `database.port` becomes `5433`, and the password is redacted in output. The exact output is stored in `results/pipeline-effective.txt`.

Render actionable errors for the broken fixture:

```bash
python validators/python/config_pipeline.py fixtures/config.broken.yaml fixtures/config.empty.yaml
```

Expected exit code is 1. The output includes file, line, column, path, and offending input; see `results/pipeline-broken.txt`.
