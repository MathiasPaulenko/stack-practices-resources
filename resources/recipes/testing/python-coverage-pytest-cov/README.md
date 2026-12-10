# pytest-cov Sample Project

Companion project for the StackPractices recipe [Measure and Enforce Python Test Coverage with pytest-cov](https://stackpractices.com/recipes/python-coverage-pytest-cov/).

## Files

- `pyproject.toml` — branch-coverage configuration with `[tool.coverage.*]`.
- `.coveragerc` — legacy `coverage.py` config file.
- `line.coveragerc` — line-only configuration used to reproduce the comparison.
- `tox.ini` — run tests across Python versions with `pytest-cov`.
- `github_actions_coverage.yml` — GitHub Actions workflow with Codecov and `diff-cover`.
- `sample_app/` — tiny package with `User` and `UserService`.
- `tests/` — pytest test suite.
- `evidence/coverage-experiment.md` — measured local outputs and caveats.
- `evidence/coverage-results.svg` — chart generated from the measured totals.
- `evidence/coverage-report.png` — cropped capture of the generated HTML report.

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate  # .venv\Scripts\activate on Windows
pip install -e ".[test]"
pytest
```

This runs the tests and enforces `fail_under = 80` with branch coverage.

## Useful commands

```bash
pytest --cov=sample_app --cov-report=html
pytest -n auto --cov=sample_app --cov-report=term-missing
coverage combine
coverage report
diff-cover coverage.xml --compare-branch=origin/main --fail-under=100
```

## Reproduce the line-versus-branch comparison

The default `pyproject.toml` enables branch coverage. To measure line coverage
without the pytest-cov plugin, use the separate configuration:

```bash
python -m pytest --cov=sample_app --cov-report=term-missing --cov-branch

export COVERAGE_RCFILE=line.coveragerc
python -m coverage run -m pytest -p no:cov -o addopts=
python -m coverage report -m
unset COVERAGE_RCFILE
```

PowerShell equivalent:

```powershell
$env:COVERAGE_RCFILE = "line.coveragerc"
python -m coverage run -m pytest -p no:cov -o addopts=
python -m coverage report -m
Remove-Item Env:COVERAGE_RCFILE
```

The measured result for the checked-in sample is recorded in
`evidence/coverage-experiment.md`. It is a reproducibility record, not a
performance benchmark.
