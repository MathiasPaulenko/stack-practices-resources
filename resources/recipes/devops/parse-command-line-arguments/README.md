# Parse Command Line Arguments — Companion Resources

Companion lab for the [Parse Command Line Arguments recipe](https://stackpractices.com/recipes/parse-command-line-arguments/) on StackPractices.

The lab implements the same small `filex` CLI three times: Python `argparse`, Node.js Commander, and Java picocli. Each implementation supports subcommands, typed options, boolean flags, stdin/stdout through `-`, business-rule exit codes, and `--` for dash-prefixed filenames.

## Layout

| Path | Description |
|---|---|
| `examples/quickstart_argparse.py` | Minimal Python argparse example embedded in the recipe |
| `examples/quickstart_commander.js` | Minimal Commander example embedded in the recipe |
| `java-src/FilexQuickstart.java` | Minimal picocli example embedded in the recipe |
| `examples/filex_argparse.py` | Python argparse implementation |
| `examples/filex_commander.js` | Node.js Commander implementation |
| `java-src/FilexCli.java` | Java picocli implementation |
| `examples/config_probe_argparse.py` | Python configuration-precedence probe |
| `examples/config_probe_commander.js` | Commander configuration-precedence probe |
| `java-src/ConfigProbe.java` | picocli configuration-precedence probe |
| `fixtures/` | Shared input files, including a filename that starts with `--` |
| `scripts/run_experiment.py` | Runs 14 behavior cases and four precedence scenarios through all three runtimes |
| `scripts/build_matrix.py` | Derives the behavior matrix from measured runs |
| `scripts/build_config_precedence.py` | Derives the precedence dataset and SVGs from measured runs |
| `scripts/test-evidence.py` | Oracle checks for outputs, exit codes, stderr, and help snapshots |
| `scripts/test-quickstarts.py` | Smoke tests for the quickstart files embedded in the recipe |
| `snapshots/` | Golden help output for each runtime |
| `results/` | Captured transcripts, `runs.json`, `matrix.json`, and precedence artifacts |

## Reproduce

Prerequisites: Python 3.11+, Node.js 20+, JDK 21, and either Maven 3.9+ or Docker. The runner uses local Maven when available and falls back to the `maven:3.9.11-eclipse-temurin-21` Docker image.

```bash
python scripts/run_experiment.py
python scripts/build_matrix.py
python scripts/build_config_precedence.py
python scripts/test-evidence.py
python scripts/test-quickstarts.py
```

The checked run contains 54 process executions: 42 CLI-behavior runs (14 cases × 3 runtimes) plus 12 configuration-precedence probes (4 scenarios × 3 runtimes). `test-evidence.py` verifies the happy-path bytes, stdin/stdout behavior, usage-error exit codes, stderr separation, `--` handling, missing-file failures, strict-validation failures, exact help snapshots, and cross-runtime precedence resolution.

## Manual examples

```bash
python examples/filex_argparse.py convert fixtures/sample.txt --output - --count 2 --uppercase --verbose
node examples/filex_commander.js validate fixtures/sample.txt --strict
java -cp 'target/classes;target/dependency/picocli-4.7.6.jar' FilexCli convert fixtures/sample.txt --output -
```

On Linux or macOS, use `:` instead of `;` in the Java classpath.
