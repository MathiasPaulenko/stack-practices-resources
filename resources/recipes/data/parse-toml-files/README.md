# Parse TOML Files — cross-runtime lab

Reproducible companion for the StackPractices recipe on parsing and writing TOML. The same fixtures go through Python (`tomllib`, `tomli-w`, `tomlkit`), JavaScript (`smol-toml`), and Java (`tomlj` + Jackson `TomlMapper`). Raw transcripts and the generated matrix live in `results/`.

This is not a speed benchmark. It measures behavior: where table keys land, which parser reports line and column, how many errors come back in one pass, what happens to large integers, and whether comments survive a rewrite.

## Layout

- `fixtures/valid.toml`: shared valid service configuration.
- `fixtures/ownership-trap.toml`: keys that look root-level but belong to the latest table or array entry.
- `fixtures/commented.toml`: round-trip fixture with comments and formatting.
- `fixtures/duplicate-key.toml`, `unterminated.toml`, and `multi-error.toml`: parse-failure probes.
- `fixtures/types.toml`, `big-int.toml`, and `proto.toml`: type, integer-range, and special-key probes.
- `fixtures/dotted-keys.toml` and `literal-strings.toml`: syntax probes for dotted keys and literal/escaped strings.
- `fixtures/inline-table-v1-1.toml`: TOML 1.1 inline-table probe with newlines and a trailing comma.
- `examples/`: copyable read/write examples used verbatim in the recipe.
- `runners/`: behavior probes for Python and Node.js.
- `java-src/TomlQuickstart.java`: copyable Java example used verbatim in the recipe.
- `java-src/TomlLab.java`: Java behavior probe.
- `scripts/run_experiment.py`: runs the full matrix and writes `results/runs.json` plus one transcript per run.
- `scripts/build_matrix.py`: regenerates `results/matrix.json` and the SVG matrices.
- `scripts/test-evidence.py`: regression checks for the measured claims.

## Run it

Python dependencies:

```bash
python -m pip install -r requirements.txt
```

Node dependencies:

```bash
npm ci
```

Java requires JDK 21 and Maven 3.9+. If `mvn` is not on `PATH`, point `MAVEN_CMD` at the Maven executable before running the harness. On Windows that usually means `mvn.cmd`.

```bash
python scripts/run_experiment.py
python scripts/build_matrix.py
python scripts/test-evidence.py
```

The measured run on 2026-12-18 used Python 3.15.2, tomli-w 1.2.0, tomlkit 0.15.2, Node.js 26.13.1, smol-toml 1.9.1, Java 21, Maven 3.9.11, tomlj 2.2.0, and Jackson dataformat TOML 2.22.4.

## Evidence dating and provenance

`results/runs.json` carries `methodology.measuredAt`: the date of the original measurement. `run_experiment.py` writes it once and never overwrites it on re-runs, so re-verification reproduces byte-identical artifacts and the date keeps meaning "when this evidence was first measured". Deleting `results/` and starting over counts as a new measurement and stamps a new date. `build_matrix.py` reads the date from `runs.json`; no date is hardcoded in the renderers.

The duplicate-key fixture quoted inline in the recipe is `fixtures/duplicate-key.toml`, byte for byte. The error messages the recipe cites for it come verbatim from `results/python-parse-duplicate-key.txt`, `results/node-parse-duplicate-key.txt`, and `results/java-parse-duplicate-key.txt`. `test-evidence.py` pins the fixture content, those messages, and cross-checks every row of `runs.json` against its raw transcript.

## Quickstart examples

From this directory:

```bash
python examples/python_read_write.py
python examples/python_edit_comments.py
node examples/node_read_write.mjs
mvn -q compile exec:java -Dexec.mainClass=TomlQuickstart
```

Each example reads `fixtures/valid.toml` or `fixtures/commented.toml` and writes a generated file under `results/`. The exact quickstart transcripts are stored as `results/example-*.txt`.

## What the lab demonstrates

- `fixtures/ownership-trap.toml` parses cleanly in all three runtimes, but `features` lands at `database.server.features` and the date/time values land inside `servers[1]`.
- The duplicate/unterminated probes all fail, but `tomlj` returns two errors for `multi-error.toml` while `tomllib`, `tomlkit`, and `smol-toml` stop at one.
- Python and Java preserve `9007199254740993` exactly. `smol-toml` rejects it rather than losing integer precision.
- Only the `tomlkit` round-trip keeps `# development port`. `tomli-w`, `smol-toml`, and Jackson rewrite the data without comments.
- Dotted keys land at the same nested paths in every runtime, and literal strings round-trip backslashes as data.
- `tomllib`, `tomlkit`, and `smol-toml` accept the TOML 1.1 multiline inline table. In the Java stack, `tomlj` accepts the syntax pass but Jackson `TomlMapper` rejects the newline at data-binding time.
