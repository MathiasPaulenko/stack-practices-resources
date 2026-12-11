# File Upload Validation — Companion Lab

Measured validation lab for [File Upload Validation](https://stackpractices.com/recipes/file-upload-validation/).

The lab builds a 24-file adversarial corpus and runs the same policy through three dependency-light implementations: Python, Node.js, and Java. The measured run showed the same accept/reject decision in all three runtimes for every fixture.

## Requirements

- Python 3.11+; Pillow is required only to rebuild JPEG/EXIF fixtures
- Node.js 20+
- Java 17+ available as `java` and `javac` on `PATH` for the cross-runtime run
- No Redis, antivirus daemon, or web server is required

## Run

```bash
python tools/build_fixtures.py --out fixtures
python -m upload_lab --fixtures fixtures/manifest.json --runtime all --out evidence/upload-matrix.json
python tools/render_matrix.py --evidence evidence/upload-matrix.json --out assets
python tools/verify_exif.py fixtures/files/exif-gps.jpg evidence/exif-report.json evidence/exif-gps-reencoded.jpg
python tools/render_evidence_panel.py --matrix evidence/upload-matrix.json --exif evidence/exif-report.json --out assets
```

If Java is not on `PATH`, point `JAVA_CMD` to the executable first.

Run the tests:

```bash
python -m pytest tests/ -q
```

## What the measured run shows

The transcript is in [`evidence/upload-lab-output.txt`](evidence/upload-lab-output.txt). In the 2026-12-11 run:

- 24/24 fixtures produced the same accept/reject decision in Python 3.15.2, Node.js 26.13.1, and Temurin Java 21.0.13.1.
- Extension-only accepted 17/19 invalid fixtures.
- MIME-only accepted 17/19 invalid fixtures.
- Magic-bytes-only accepted 13/19 invalid fixtures and rejected the valid SVG because SVG is a text format.
- The full pipeline accepted 5/5 valid fixtures and 0/19 invalid fixtures.

The full matrix is in [`evidence/upload-matrix.json`](evidence/upload-matrix.json). The generated SVGs are in [`assets/`](assets/). EXIF verification is in [`evidence/exif-report.json`](evidence/exif-report.json): the fabricated GPS EXIF block exists before re-encoding and is absent after it.

## Files

| Path | Purpose |
| --- | --- |
| `tools/build_fixtures.py` | Generates the adversarial corpus and manifest with SHA-256 hashes |
| `upload_validator_core.py` | Copy-pasteable Python core: size, extension, MIME, magic bytes, and archive preflight |
| `upload_lab/validator.py` | Python reference validator; adds deep format parsing and filename policy around the core |
| `node/upload_validator_core.js` | Copy-pasteable Node.js core shared with the measured validator |
| `node/upload_validator.js` | Node.js implementation of the same policy |
| `java/UploadValidatorCore.java` | Copy-pasteable Java core shared with the measured validator |
| `java/UploadValidator.java` | Java implementation of the same policy |
| `upload_lab/__main__.py` | Cross-runtime runner and pipeline comparison |
| `tools/render_matrix.py` | Generates localized desktop/mobile SVG matrices |
| `tools/render_evidence_panel.py` | Generates the visual EXIF and archive-preflight evidence panels |
| `tools/verify_exif.py` | Re-encodes the EXIF fixture and verifies metadata removal |
| `fixtures/` | Generated corpus; small files, including a bounded ZIP bomb fixture |
| `evidence/` | Raw measured output used by the article |
| `upload_quota.py` | Redis quota example: consume quota only after validation succeeds |
| `nginx-uploads.conf` | Safe serving headers for uploaded files |
| `legacy/` | Earlier snippets kept for reference; not the measured pipeline |

The validators are intentionally dependency-light so the experiment is reproducible. They are not a replacement for production parsers, antivirus scanning, or a dedicated XML sanitizer. Use them to verify layer behavior and rejection order, then wire the same policy into the mature parser/stack your application already trusts.
