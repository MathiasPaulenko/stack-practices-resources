# Parse Config Files — laboratorio de validación

Companion reproducible de la receta de StackPractices sobre validación de configuración al arranque. Ejecuta las mismas fixtures YAML/JSON en Python/Pydantic, JavaScript/Zod, Java/Jackson+Jakarta Validation y Go/yaml.v3, y guarda la salida cruda en `results/`.

No mide velocidad. Mide comportamiento: coerción, claves desconocidas, campos ausentes, acumulación de errores, línea/columna en errores machine-readable y códigos de salida.

## Estructura

- `fixtures/config.valid.yaml` y `config.valid.json`: configuración válida equivalente.
- `fixtures/config.broken.yaml`: un archivo con type drift, enum inválido, un campo ausente y password corto.
- `fixtures/probe.unknown.yaml`: sonda de typos/claves desconocidas.
- `fixtures/probe.semantic.yaml`: errores de schema sin ruido de coerción YAML.
- `fixtures/config.base.yaml` + `config.prod.yaml`: ejemplo de capas y sustitución de entorno.
- `fixtures/config.empty.yaml`: overlay vacío usado para renderizar errores de la fixture rota.
- `validators/`: validadores equivalentes para Python, Node.js, Java y Go.
- `scripts/run_experiment.py`: ejecuta la matriz y escribe `results/runs.json` más una transcripción por corrida.
- `scripts/build_matrix.py`: regenera `results/matrix.json` y los heatmaps SVG.
- `scripts/build_provenance.py`: regenera `results/config-merge-trace.json` y los SVG de procedencia del merge.

## Ejecutarlo

Dependencias de Python:

```bash
python -m pip install -r validators/python/requirements.txt
```

Dependencias de Node:

```bash
cd validators/node
npm ci
cd ../../
```

Java y Go corren en imágenes Docker pineadas; no hace falta instalar JDK ni Go localmente. Docker debe estar activo.

```bash
python scripts/run_experiment.py
python scripts/build_matrix.py
python scripts/build_provenance.py
```

El experimento usó estas versiones el 2026-12-08: Python 3.15.2, Pydantic 2.14.3, PyYAML 6.0.3, Node.js 26.13.1, Zod según `validators/node/package-lock.json`, `maven:3.9.11-eclipse-temurin-17`, Jackson 2.18.2, Hibernate Validator 8.0.1.Final, `golang:1.25-alpine` y yaml.v3 3.0.1.

## Ejemplo trabajado del pipeline

Valida la configuración base/producción después de resolver el placeholder del secreto:

```bash
DB_PASSWORD=dev-only-password \
python validators/python/config_pipeline.py fixtures/config.base.yaml fixtures/config.prod.yaml
```

Resultado esperado: `database.host` queda en `db.internal`, `database.port` en `5433` y la password aparece redacted. La salida exacta está en `results/pipeline-effective.txt`.

Genera errores accionables para la fixture rota:

```bash
python validators/python/config_pipeline.py fixtures/config.broken.yaml fixtures/config.empty.yaml
```

El código de salida esperado es 1. La salida incluye archivo, línea, columna, path e input problemático; ver `results/pipeline-broken.txt`.
