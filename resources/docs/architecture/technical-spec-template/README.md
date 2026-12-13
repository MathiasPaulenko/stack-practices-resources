# Technical Specification Template — Companion

Companion files for the [technical spec template](https://stackpractices.com/docs/technical-spec-template/) on StackPractices.

## Files

| File | What it is |
|------|------------|
| `technical-spec-template.md` | Blank English template, ready to copy into `docs/specs/` |
| `technical-spec-template.es.md` | Blank Spanish template with the same contract and requirement IDs |
| `example-filled-spec.md` | Complete English example: Orders Service v2 validation migration |
| `example-filled-spec.es.md` | The same filled example in Spanish |
| `broken-spec.fixture.md` | Intentionally broken fixture used to prove what the validator catches |
| `validate_spec.py` | Dependency-free Python validator for the spec contract |
| `corpus/corpus.csv` | Manual coding of 11 public design docs, enhancement proposals, and RFCs |
| `corpus/methodology.md` | Selection criteria, coding rule, pinned source URLs, and scope limits |
| `scripts/build_corpus_charts.py` | Dependency-free generator for the localized corpus SVGs |
| `scripts/spec-validation-terminal.tape` | VHS tape that regenerates the terminal evidence video |
| `results/` | Validator output, generated charts, and terminal capture assets from the documented run |
| `tests/` | Pytest suite for the validator and chart generation |

## Validate a spec

Requires Python 3.10+; there are no third-party runtime dependencies.

```bash
python validate_spec.py example-filled-spec.md
python validate_spec.py example-filled-spec.es.md
python validate_spec.py broken-spec.fixture.md
python validate_spec.py path/to/your-spec.md --json
```

Expected results in this repo:

- `example-filled-spec.md` exits `0` with zero errors.
- `example-filled-spec.es.md` exits `0` with zero errors.
- `broken-spec.fixture.md` exits `1`; the recorded output is in `results/validation-broken.txt`.

The validator is intentionally narrower than a general markdown linter. It checks the contract that makes this template reviewable: required sections, placeholders, valid status metadata, unique requirement IDs, measurable NFRs, traced acceptance checks, real alternatives, rollback trigger/action, owned open questions, and a dated change log for approved specs.

## Run the checks

```bash
python -m pytest tests -q
python scripts/build_corpus_charts.py
```

The test suite and chart generator were run on 2026-12-13. Chart SVGs are written to `results/charts/` and mirrored into the website's `public/assets/images/` directory.

To regenerate the terminal evidence, install VHS and ffmpeg, then run these commands from this directory:

```bash
vhs scripts/spec-validation-terminal.tape
ffmpeg -y -sseof -0.1 -i results/captures/spec-validation-terminal.mp4 -frames:v 1 -update 1 results/captures/spec-validation-terminal-poster.webp
```

The capture is reproducible evidence, not a mockup: it runs the validator against both filled examples and the intentionally broken fixture. VHS and ffmpeg are documentation dependencies only; the validator itself stays dependency-free.

## Corpus caveat

The corpus is a directional sample of 11 public documents from CockroachDB, Kubernetes, OpenShift, and Rust. Empty or `N/A` scaffold sections are coded as absent. Percentages are percentages of those 11 documents only, not industry-wide estimates.
