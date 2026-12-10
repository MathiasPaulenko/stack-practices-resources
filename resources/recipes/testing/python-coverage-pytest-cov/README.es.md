# Proyecto de ejemplo de pytest-cov

Proyecto companion para la receta de StackPractices [Medir y Exigir Cobertura de Tests con pytest-cov](https://stackpractices.com/es/recipes/python-coverage-pytest-cov/).

## Archivos

- `pyproject.toml` — configuración de branch coverage con `[tool.coverage.*]`.
- `.coveragerc` — archivo de configuración legacy de `coverage.py`.
- `line.coveragerc` — configuración de solo líneas para reproducir la comparación.
- `tox.ini` — ejecuta tests en varias versiones de Python con `pytest-cov`.
- `github_actions_coverage.yml` — workflow de GitHub Actions con Codecov y `diff-cover`.
- `sample_app/` — paquete mínimo con `User` y `UserService`.
- `tests/` — suite de tests con pytest.
- `evidence/coverage-experiment.md` — outputs locales medidos y sus caveats.
- `evidence/coverage-results.svg` — gráfico generado a partir de los totales medidos.
- `evidence/coverage-report.png` — captura recortada del reporte HTML generado.

## Inicio rápido

```bash
python -m venv .venv
source .venv/bin/activate  # .venv\Scripts\activate en Windows
pip install -e ".[test]"
pytest
```

Esto ejecuta los tests y exige `fail_under = 80` con branch coverage.

## Comandos útiles

```bash
pytest --cov=sample_app --cov-report=html
pytest -n auto --cov=sample_app --cov-report=term-missing
coverage combine
coverage report
diff-cover coverage.xml --compare-branch=origin/main --fail-under=100
```

## Reproducir la comparación entre line y branch coverage

El `pyproject.toml` activa branch coverage por defecto. Para medir solo líneas
sin el plugin de pytest-cov, usa la configuración separada:

```bash
python -m pytest --cov=sample_app --cov-report=term-missing --cov-branch

export COVERAGE_RCFILE=line.coveragerc
python -m coverage run -m pytest -p no:cov -o addopts=
python -m coverage report -m
unset COVERAGE_RCFILE
```

Equivalente en PowerShell:

```powershell
$env:COVERAGE_RCFILE = "line.coveragerc"
python -m coverage run -m pytest -p no:cov -o addopts=
python -m coverage report -m
Remove-Item Env:COVERAGE_RCFILE
```

El resultado medido del ejemplo versionado está en
`evidence/coverage-experiment.md`. Es un registro de reproducibilidad, no un
benchmark de rendimiento.
