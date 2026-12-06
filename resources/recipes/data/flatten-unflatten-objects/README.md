# Flatten/Unflatten Typed-Path Conformance Harness

Runnable reference implementations and a shared conformance corpus for flattening and unflattening nested JSON-compatible data in Python, JavaScript, and Java.

The point of this companion is not the recursion. It is the path contract: object keys and array indexes keep different types, reserved characters are quoted, empty containers are explicit terminal values, conflicts fail loudly, and deep or cyclic input is rejected instead of corrupting the output.

## What is included

| File | Purpose |
| --- | --- |
| `conformance-corpus.json` | 22 shared cases with expected outcomes: lossless, error, changed, accepted, or unsupported |
| `flatten.py` | Python reference implementation of the typed-bracket path contract |
| `flatten.js` | JavaScript/Node reference implementation |
| `FlattenUtil.java` | Java reference implementation |
| `test_flatten.py` | Python contract tests |
| `test-flatten.js` | JavaScript contract tests |
| `run_corpus.py` | Runs the Python reference implementation and `flatten-dict==0.6.0` against the corpus |
| `run-corpus.js` | Runs the JavaScript reference implementation and `flat==6.0.1` against the corpus |
| `RunCorpus.java` | Runs the Java reference implementation and `json-flattener==0.18.5` against the corpus |
| `merge_results.py` | Merges the three runtime-specific result files into `results.json` and `results-summary.csv` |
| `generate_matrix_svg.py` | Generates the localized desktop/mobile SVG heatmaps used by the article |
| `results.json` | Combined measured output from the run documented here |
| `results-summary.csv` | Compact case-by-case outcome matrix |
| `conformance-console.txt` | Captured terminal output for the documented run |
| `sample.json` | Small happy-path payload used by the language demos |
| `requirements.txt` | Python dependency pin |
| `package.json` | Node dependency pin and scripts |
| `pom.xml` | Java dependency/build pins |

## Run it

### Python

```bash
python -m venv .venv
source .venv/bin/activate  # Git Bash on Windows: source .venv/Scripts/activate
python -m pip install -r requirements.txt
python test_flatten.py
python run_corpus.py
```

### JavaScript

```bash
npm install
node test-flatten.js
node run-corpus.js
```

### Java

Java 17+ is required. If you do not have a local JDK, use Docker:

```bash
docker run --rm -v "$PWD:/work" -w /work maven:3.9.11-eclipse-temurin-17 mvn -q compile
docker run --rm -v "$PWD:/work" -w /work maven:3.9.11-eclipse-temurin-17 mvn -q exec:java -Dexec.mainClass=RunCorpus
```

On Windows Git Bash, use the prefixed variants so MSYS does not rewrite `/work` as a Windows path:

```bash
MSYS_NO_PATHCONV=1 docker run --rm -v "$PWD:/work" -w /work maven:3.9.11-eclipse-temurin-17 mvn -q compile
MSYS_NO_PATHCONV=1 docker run --rm -v "$PWD:/work" -w /work maven:3.9.11-eclipse-temurin-17 mvn -q exec:java -Dexec.mainClass=RunCorpus
```

### Merge the evidence

```bash
python merge_results.py
```

Expected summary from the documented run:

```text
python corpus: 34/44 implementation results match the contract
javascript corpus: 32/44 implementation results match the contract
java corpus: 38/44 implementation results match the contract
merged corpus: 104/132 implementation results match the contract
```

`conformance-console.txt` contains the captured output. The three reference implementations pass all 22 contract cases each; the lower totals come from comparing production libraries whose defaults intentionally make different trade-offs.

## Regenerate the article graphics

```bash
python generate_matrix_svg.py --output-dir <path-to-stackpractices-web>/public/assets/images
```

This writes localized desktop and mobile SVGs:

- `flatten-unflatten-conformance-matrix.svg`
- `flatten-unflatten-conformance-matrix.es.svg`
- `flatten-unflatten-conformance-matrix-mobile.svg`
- `flatten-unflatten-conformance-matrix-mobile.es.svg`

## Source

- [Flatten and Unflatten Nested Objects](https://stackpractices.com/recipes/flatten-unflatten-objects/)
