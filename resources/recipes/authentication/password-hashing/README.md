# Password Hashing with bcrypt, Argon2id and PBKDF2

Companion code for [How to Hash Passwords Securely](https://stackpractices.com/recipes/password-hashing/).

This repository directory is a small laboratory, not just a set of snippets. It contains runnable examples in Python, Node.js and Java, cross-language verification vectors, edge-case probes, a legacy migration demo, a reproducible benchmark matrix and the scripts used to generate the published charts.

## Requirements

- Python 3.11+ with `pip`
- Node.js 20+
- JDK 17+ and Maven 3.8+
- Python dependencies: `pip install -r requirements.txt`
- Node dependencies: `npm install`

The measured artifacts in `outputs/` were produced with Python 3.15.2, Node.js 26.13.1, OpenJDK 21.0.13.1 and Bouncy Castle 1.87 on Windows 11. Treat them as controlled library measurements on one machine, not as universal language benchmarks.

## Files

| File | Description |
| --- | --- |
| `hash_bcrypt.py` / `hash_bcrypt.js` / `HashBcrypt.java` | bcrypt hash and verify examples |
| `hash_argon2.py` / `hash_argon2.js` / `HashArgon2.java` | Argon2id hash and verify examples |
| `hash_pbkdf2.py` / `hash_pbkdf2.js` / `HashPBKDF2.java` | PBKDF2-HMAC-SHA-256 examples |
| `examples/quickstart.py` / `examples/quickstart.js` / `examples/Quickstart.java` | Copyable quickstart implementations for each language |
| `QuickstartContract.java` | Java quickstart contract checks for salt freshness, verification, and malformed inputs |
| `maven_utils.py` | Maven executable resolution for Python harnesses on Windows |
| `verify_vectors.py` / `verify_vectors.js` / `VerifyVectors.java` | Cross-language fixture and RFC 6070 vector checks |
| `vectors.properties` | Shared verification fixtures |
| `benchmark_passwords.py` / `benchmark_passwords.js` / `BenchmarkPasswords.java` | Per-runtime benchmark harness |
| `run_benchmarks.py` | Runs the full 3×3×3 matrix and writes the pinned dataset |
| `measure_argon2_concurrency.py` | Measures Argon2id memory and latency under concurrent verification |
| `measure_argon2_memory_trace.py` | Captures time-resolved RSS allocation, plateau, and release traces |
| `edge_cases.py` / `edge_cases.js` / `EdgeCases.java` | bcrypt 72-byte, malformed-hash, and Unicode behavior probes |
| `migration_demo.py` / `migration_demo.js` / `MigrationDemo.java` | verify-then-rehash migration demonstrations |
| `run_evidence.py` | Regenerates verification, edge-case, migration and example transcripts |
| `make_charts.py` | Generates the bilingual SVG charts from pinned JSON data |
| `test_password_hashing.py` | Python regression tests |
| `pom.xml` | Java dependencies and exec configuration |
| `requirements.txt` | Python dependencies |
| `package.json` | Node.js dependencies |

## Quick start

### Python

```bash
pip install -r requirements.txt
python hash_bcrypt.py
python hash_argon2.py
python hash_pbkdf2.py
```

### Node.js

```bash
npm install
npm run bcrypt
npm run argon2
npm run pbkdf2
```

### Java

```bash
mvn compile
mvn exec:java -Dexec.mainClass=HashBcrypt
mvn exec:java -Dexec.mainClass=HashArgon2
mvn exec:java -Dexec.mainClass=HashPBKDF2
```

## Verification and edge cases

The copyable page examples live in `examples/` and run directly: `python examples/quickstart.py`, `node examples/quickstart.js`, or `mvn exec:java -Dexec.mainClass=Quickstart`.

```bash
python verify_vectors.py
node verify_vectors.js
mvn exec:java -Dexec.mainClass=VerifyVectors
python edge_cases.py
python -m pytest -q
```

The vector suite verifies the same bcrypt and Argon2id fixture hashes in all three runtimes and checks the RFC 6070 PBKDF2 vectors. The edge-case probe documents implementation boundaries, including Unicode normalization behavior. In particular: Python `bcrypt` 5.0.0 rejects input longer than 72 bytes, while the tested Node.js `bcrypt` and Bouncy Castle implementations accept it and reproduce the classic truncation collision.

`run_evidence.py` executes the vector checks, examples, migration demos and edge probes, then writes compact transcripts under `outputs/`.

## Benchmarks

Run the complete matrix:

```bash
python run_benchmarks.py
```

It measures three algorithms in three runtimes:

- bcrypt cost 10, 12 and 14
- Argon2id OWASP minimum (`m=19 MiB, t=2, p=1`), RFC 9106 low-memory profile (`m=64 MiB, t=3, p=4`) and a single-lane 64 MiB control
- PBKDF2-HMAC-SHA-256 at 210k, 600k and 1M iterations

The primary metric is in-process wall time per hash: median, p95, minimum and maximum over seven measured runs after two warmups. Process startup is excluded. Results are written to `outputs/benchmark-results.json` and `outputs/benchmark-summary.csv`.

Run one cell manually when tuning a single runtime:

```bash
python benchmark_passwords.py --algorithm bcrypt --profile cost12 --output /tmp/bcrypt.json
node benchmark_passwords.js --algorithm argon2id --profile rfc-low-memory --output /tmp/argon2.json
mvn exec:java -Dexec.mainClass=BenchmarkPasswords -Dexec.args="--algorithm pbkdf2 --profile owasp-fips --output /tmp/pbkdf2.json"
```

The Java implementation uses Bouncy Castle's pure Java bcrypt and Argon2 code. Python and Node.js use native bindings for bcrypt and Argon2. Compare implementation behavior and parameter scaling; do not read the matrix as a verdict about language runtimes.

## Argon2id concurrency and charts

```bash
python measure_argon2_concurrency.py
python measure_argon2_memory_trace.py
python make_charts.py
```

The concurrency script starts simultaneous verifiers in fresh Python processes, samples peak RSS every 5 ms and writes `outputs/argon2-concurrency.json`. The trace script reruns the same cells with a 1 ms target sampler and a 40 ms post-completion tail, selects the trial closest to the median peak for each cell, and writes `outputs/argon2-memory-trace.json`. The chart script reads the pinned benchmark JSON files and writes desktop, mobile, English and Spanish SVGs to `outputs/charts/`.

## Migration demos

```bash
python migration_demo.py --output /tmp/migration-python.json
node migration_demo.js --output /tmp/migration-node.json
mvn exec:java -Dexec.mainClass=MigrationDemo -Dexec.args="--output /tmp/migration-java.json"
```

Each demo verifies a legacy unsalted MD5 password, rehashes it with Argon2id, rejects a wrong password and performs a dummy verification for a missing user. The pattern is verify-then-rehash during login; it does not require a password reset for every user.
