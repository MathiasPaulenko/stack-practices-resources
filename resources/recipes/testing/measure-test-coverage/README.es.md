# Medir Cobertura de Tests — Laboratorio ejecutable de coverage gates

Companion de la [receta de StackPractices](https://stackpractices.com/es/recipes/measure-test-coverage/). Usa el mismo fixture de costo de envío en Python, JavaScript y Java, divide los tests en shards `standard` y `express`, fusiona los datos crudos de cobertura y recién después evalúa el gate.

El manifiesto medido está en `evidence/coverage-merge-manifest.json`. La corrida actual se registró el 2026-12-26 con Python 3.15.2, pytest 8.3.5, pytest-cov 7.1.0, coverage.py 7.17.3, Node 26.13.1, c8 12.0.0, Java 21.0.13.1, Maven 3.9.11 y JaCoCo 0.8.13.

## Estructura

| Ruta | Qué demuestra |
|---|---|
| `coverage-gate.yml` | La forma en GitHub Actions: los shards suben datos crudos `.coverage.*`, el job de gate los combina, genera XML y aplica el umbral |
| `python/` | Fixture pytest-cov con branch coverage, paths relativos, gate combinado del 80% y comparación del patch para subprocesos |
| `javascript/` | Fixture c8; fusionar JSON crudo de V8 funciona, mientras `--all` expone `untested.js` y hace fallar correctamente el gate agregado de líneas |
| `java/` | Fixture Maven + JaCoCo con reglas separadas para LINE y BRANCH |
| `scripts/verify_lab.py` | Reejecuta los tres stacks y regenera los excerpts de evidencia |
| `evidence/` | Excerpts estables y manifiesto legible por máquina de la corrida medida |

## Ejecutarlo

Requisitos: Python 3.11+, Node 20+, Java 21+ y Maven 3.9+ en `PATH`.

```bash
python scripts/verify_lab.py
```

El script crea `python/.venv`, instala ahí las versiones pineadas de pytest/coverage, ejecuta `npm ci` si falta `node_modules`, corre dos shards de tests por stack, fusiona sus datos crudos y reescribe `evidence/`. Si Maven no está en `PATH`, indícalo así:

```bash
MAVEN=/opt/apache-maven/bin/mvn python scripts/verify_lab.py
```

En Windows usa la misma variable con la ruta de instalación de Maven, por ejemplo `MAVEN=C:\tools\apache-maven\bin\mvn`.

## Qué mirar primero

- `evidence/python-combined-report.txt` — dos shards de 55,56% se combinan en un reporte branch-aware de 88,89%; el gate pasa solo después de `coverage combine`.
- `evidence/github-actions-python-gate-log.txt` — la corrida 51874910796 de GitHub Actions sube los artifacts ocultos `.coverage.*`, combina dos archivos, reporta 89% y escribe el reporte XML.
- `evidence/python-xml-merge-failure.txt` — `coverage combine` sale con 1 y `No data to combine` cuando el directorio solo contiene `coverage.xml`.
- `evidence/python-subprocess-off-report.txt` y `evidence/python-subprocess-on-report.txt` — el proceso hijo pasa de 0% a 70% de cobertura de archivo al activar `patch = ["subprocess"]` y combinar los dos archivos crudos.
- `evidence/python-wrong-source-report.txt` — apuntar `--cov` a `tests` pasa dos tests pero mide archivos de tests en vez del código de producción.
- `evidence/python-absolute-paths-report.txt` — combinar dos raíces absolutas de checkout tiene éxito técnico, duplica `shipping.py` y mantiene el total en 56% en vez de fusionar el archivo lógico.
- `evidence/javascript-gate-failure.txt` — c8 fusiona cuatro archivos crudos de V8 y después falla con 72,22% de líneas porque `--all` hace visible `untested.js`.
- `evidence/java-jacoco-merge-log.txt` y `evidence/java-maven-verify.txt` — dos `.exec` se fusionan antes de generar XML; el bundle pasa LINE ≥ 80% y BRANCH ≥ 60%.

Los reportes XML, HTML y lcov son salidas de build. Primero fusiona datos crudos; trata esos reportes como formatos de publicación, no como input del merge.
