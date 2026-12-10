# Coverage experiment

Measured locally on 2026-12-10 from the checked-in sample project.

## Environment

- OS: Windows
- Python: 3.15.2
- pytest: 9.2.0
- pytest-cov: 4.1.0
- coverage.py: 7.17.3
- pytest-xdist: 3.8.0
- Tests: 4

## Results

| Run | Command family | Total | Result |
|---|---|---:|---|
| Line coverage | `coverage run -m pytest -p no:cov -o addopts=` then `coverage report -m` | 96% | 4 passed |
| Branch coverage | `pytest --cov=sample_app --cov-report=term-missing --cov-branch` | 93.94% | 4 passed |
| xdist + branch | `pytest -n auto --cov=sample_app --cov-report=term-missing --cov-branch` | 93.94% | 4 passed, 33 warnings |

Branch coverage reports 25 statements, 1 missed statement, 8 branches, and 1 partial branch. The missed line is `return None` in `UserService.get_user_by_email` after a lookup miss. The line-only run reports the same missed statement but does not expose the branch denominator.

The xdist run created 32 workers for four tests on this machine. That is useful for proving that pytest-cov produced a combined report, but it is not a speed benchmark; worker startup dominated the small sample.

## Visual evidence

- `coverage-results.svg` is generated from the measured line, branch, and xdist totals. It is a comparison aid, not a second measurement.
- `coverage-report.png` is a cropped screenshot of the generated `htmlcov/index.html`. It shows the same run's statement and branch columns, including the missing count.

## Changed-line gate

To verify the failure mode rather than a clean empty diff, a temporary
untested method was added to `sample_app/services.py`, the normal XML report
was generated, and the method was removed after the check. `diff-cover` then
returned exit code 1:

```text
Failure. Coverage is below 100%.
resources/recipes/testing/python-coverage-pytest-cov/sample_app/services.py (25.0%): Missing lines 27-29
Total:   4 lines
Missing: 3 lines
Coverage: 25%
```

This is a deliberate regression probe, not part of the checked-in sample.

## Reproduce

From this directory:

```bash
python -m pytest --cov=sample_app --cov-report=term-missing --cov-branch

export COVERAGE_RCFILE=line.coveragerc
python -m coverage run -m pytest -p no:cov -o addopts=
python -m coverage report -m
unset COVERAGE_RCFILE

python -m pytest -n auto --cov=sample_app --cov-report=term-missing --cov-branch
```

On PowerShell, replace `export` and `unset` with `$env:COVERAGE_RCFILE = "line.coveragerc"` and `Remove-Item Env:COVERAGE_RCFILE`.

## Caveats

- The result is a single local run on Python 3.15.2, not a cross-version benchmark.
- The repository workflow still defines the supported CI matrix as Python 3.10, 3.11, and 3.12; those jobs must be run in CI to compare their results.
- Coverage percentages depend on the selected source, omitted files, test set, and tool versions.
- The experiment does not claim that branch coverage measures assertion quality. Mutation testing remains a separate signal.
