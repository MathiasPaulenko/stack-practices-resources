# Safely Extract Zip Files with Python

This companion contains the bounded extractor and the fixture corpus used by the
StackPractices recipe:

<https://stackpractices.com/recipes/python-zip-file-extraction/>

## Files

- `safe_extract.py`: standard-library extractor, central-directory policy checks,
  atomic staging, and result-matrix runner.
- `examples/basic_usage.py`: the page's copyable usage example, exercised by the
  test suite against `fixtures/basic.zip`.
- `tools/build_fixtures.py`: generates the ZIP corpus and SHA-256 manifest.
- `tools/render_results_chart.py`: renders the decision distribution from
  `evidence/results.json` as dependency-free SVG.
- `fixtures/`: small archives for traversal, absolute and drive paths, duplicate
  entries, size and ratio limits, nested archives, corruption, and valid names.
- `tests/test_safe_extract.py`: five `unittest` cases covering the contract and
  the versioned example.
- `evidence/results.json`: output from the recorded fixture run.
- `evidence/results-chart*.svg`: EN/ES desktop and mobile charts derived from
  the result matrix.

## Run

```text
python tools/build_fixtures.py
python -m unittest discover -s tests -v
python safe_extract.py --fixtures fixtures/manifest.json --out evidence/results.json
python tools/render_results_chart.py
```

To run the versioned page example from the resource root:

```powershell
Copy-Item fixtures/basic.zip upload.zip
$env:PYTHONPATH = "."
python examples/basic_usage.py
```

The fixture policy uses deliberately small limits (`4` entries, `32` declared
bytes, and a `50x` compression ratio) so the lab is safe to run locally. Adjust
these values for a real application based on its input contract. The extractor
also counts bytes read during extraction; metadata checks alone are not a complete
ZIP-bomb defense.
