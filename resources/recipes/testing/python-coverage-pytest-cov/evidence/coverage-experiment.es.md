# Experimento de cobertura

Medido localmente el 2026-12-10 sobre el proyecto de ejemplo versionado.

## Entorno

- Sistema: Windows
- Python: 3.15.2
- pytest: 9.2.0
- pytest-cov: 4.1.0
- coverage.py: 7.17.3
- pytest-xdist: 3.8.0
- Tests: 4

## Resultados

| Ejecución | Familia de comandos | Total | Resultado |
|---|---|---:|---|
| Line coverage | `coverage run -m pytest -p no:cov -o addopts=` y luego `coverage report -m` | 96% | 4 pasaron |
| Branch coverage | `pytest --cov=sample_app --cov-report=term-missing --cov-branch` | 93,94% | 4 pasaron |
| xdist + branch | `pytest -n auto --cov=sample_app --cov-report=term-missing --cov-branch` | 93,94% | 4 pasaron, 33 warnings |

Branch coverage reporta 25 sentencias, 1 sentencia faltante, 8 ramas y 1 rama parcial. La línea faltante es `return None` en `UserService.get_user_by_email` después de una búsqueda sin coincidencias. La ejecución solo por líneas reporta la misma sentencia faltante, pero no expone el denominador de ramas.

La ejecución con xdist creó 32 workers para cuatro tests en esta máquina. Sirve para demostrar que pytest-cov produjo un reporte combinado, pero no es un benchmark de velocidad: el arranque de workers dominó este ejemplo pequeño.

## Evidencia visual

- `coverage-results.svg` se genera a partir de los totales medidos de line, branch y xdist. Sirve para comparar, no es una segunda medición.
- `coverage-report.png` es una captura recortada del `htmlcov/index.html` generado. Muestra las columnas de sentencias y ramas de la misma ejecución, incluido el recuento faltante.

## Gate de líneas cambiadas

Para verificar el fallo y no un diff limpio sin líneas que evaluar, se añadió
temporalmente un método sin tests a `sample_app/services.py`, se generó el
reporte XML normal y se eliminó el método después del check. `diff-cover`
devolvió el código de salida 1:

```text
Failure. Coverage is below 100%.
resources/recipes/testing/python-coverage-pytest-cov/sample_app/services.py (25.0%): Missing lines 27-29
Total:   4 lines
Missing: 3 lines
Coverage: 25%
```

Es una prueba deliberada de regresión, no parte del ejemplo versionado.

## Reproducir

Desde este directorio:

```bash
python -m pytest --cov=sample_app --cov-report=term-missing --cov-branch

export COVERAGE_RCFILE=line.coveragerc
python -m coverage run -m pytest -p no:cov -o addopts=
python -m coverage report -m
unset COVERAGE_RCFILE

python -m pytest -n auto --cov=sample_app --cov-report=term-missing --cov-branch
```

En PowerShell, reemplaza `export` y `unset` por `$env:COVERAGE_RCFILE = "line.coveragerc"` y `Remove-Item Env:COVERAGE_RCFILE`.

## Caveats

- El resultado es una sola ejecución local sobre Python 3.15.2, no un benchmark entre versiones.
- El workflow del repositorio sigue definiendo la matriz CI soportada como Python 3.10, 3.11 y 3.12; esos jobs deben ejecutarse en CI para comparar sus resultados.
- Los porcentajes dependen del source seleccionado, los archivos omitidos, la suite de tests y las versiones de las herramientas.
- El experimento no afirma que branch coverage mida la calidad de las aserciones. Mutation testing sigue siendo una señal separada.
