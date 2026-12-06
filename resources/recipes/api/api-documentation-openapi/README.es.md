# Laboratorio de compatibilidad de versiones OpenAPI

Código complementario de [OpenAPI 3.0 vs 3.1 vs 3.2: documentación de API que sobrevive al toolchain](https://stackpractices.com/es/recipes/api-documentation-openapi/).

No es un quickstart mínimo de Swagger UI. Es un fixture reproducible para comprobar qué le pasa a un contrato de API cuando atraviesa versiones de la especificación y categorías de herramientas: linting, renderizado en navegador, generación de código y frameworks productores.

## Qué incluye

- `fixtures/openapi-3.0.yaml`, `openapi-3.1.yaml`, `openapi-3.2.yaml`: la misma API de catálogo de libros en tres dialectos OpenAPI. El fixture usa bearer auth, API key, errores RFC 7807, paginación, subida/descarga binaria, polimorfismo, una operación deprecada, campos nullable, ejemplos y `$ref`s compartidos. La versión 3.2 además usa tags anidados, una operación `QUERY` e `itemSchema` para server-sent events.
- `fixtures/book-api-v1.yaml`, `book-api-v2.yaml`: una evolución del contrato usada para comparar breaking changes en clientes generados.
- `renderers/`: harnesses HTML pineados para Swagger UI 5.36.0, Redoc 3.3.0 y Scalar 1.87.0.
- `scripts/`: generación de fixtures, lint, smoke tests de renderers, generación de SDKs, exportación FastAPI, verificación SpringDoc y normalización de resultados.
- `java/`: un proyecto pequeño de Spring Boot/SpringDoc que se construye con Maven y expone `/v3/api-docs`.
- `results/`: la evidencia medida: matrices JSON/CSV, logs, capturas, patches de SDK y assets SVG.

## Reproducir la instantánea medida

Probado localmente el 2026-12-06 con Node.js 26.13.1, Python 3.15.2, Docker 29.10.1, Redocly CLI 2.87.0, Spectral 6.17.1, FastAPI 0.165.2, SpringDoc 3.2.1 y OpenAPI Generator 7.28.0. Las versiones exactas están pineadas en los scripts.

```bash
cd resources/recipes/api/api-documentation-openapi
npm ci
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python scripts/generate_fixtures.py
python scripts/run_linter_matrix.py
python scripts/export_fastapi_openapi.py --output results/fastapi-openapi.json
node scripts/smoke_renderers.cjs
python scripts/build_matrix_assets.py
```

`node scripts/smoke_renderers.cjs` sirve el fixture localmente, abre cada renderer en Chrome headless, comprueba si aparecen las operaciones 3.2 `QUERY` y SSE, y escribe `results/renderer-smoke.json` junto con capturas.

## Ejecutar la matriz de generadores

Los scripts esperan una shell estilo Linux, Java, Maven y espacio suficiente para el jar de OpenAPI Generator. Docker es la forma más fácil de reproducirlos en Windows o macOS. En Git Bash de Windows, prefija cada `docker run` con `MSYS_NO_PATHCONV=1`; si no, MSYS reescribe `/workspace` como una ruta de Windows y el contenedor ni arranca:

```bash
docker run --rm \
  -v openapi-docs-m2:/root/.m2 \
  -v "$PWD:/workspace" \
  -w /workspace \
  maven:3.9.11-eclipse-temurin-17 \
  bash scripts/run_generator_matrix.sh

docker run --rm \
  -v openapi-docs-m2:/root/.m2 \
  -v "$PWD:/workspace" \
  -w /workspace \
  maven:3.9.11-eclipse-temurin-17 \
  bash scripts/run_sdk_versioning_matrix.sh

python scripts/summarize_sdk_diffs.py
```

La primera matriz escribe `results/generator-matrix.csv`. En la instantánea medida, OpenAPI Generator 7.28.0 aceptó el fixture 3.0, generó clientes para 3.1 mientras imprimía su aviso de soporte beta, y falló antes de generar con el fixture 3.2. Los logs en `results/logs/` son la parte importante: un código de salida cero no prueba soporte completo de la semántica 3.1.

## Verificar el productor SpringDoc

```bash
docker run --rm \
  -v openapi-docs-m2:/root/.m2 \
  -v "$PWD:/workspace" \
  -w /workspace \
  maven:3.9.11-eclipse-temurin-17 \
  bash scripts/verify_springdoc.sh
```

El script construye el jar ejecutable de Spring Boot, lo arranca, guarda el documento generado en `results/springdoc-openapi.json` e imprime la versión OpenAPI emitida. En la ejecución medida SpringDoc emitió `3.1.0`. FastAPI 0.165.2 también emitió `3.1.0`; cambiar esa cadena superior a `3.2.0` no añade por sí sola las capacidades de 3.2.

## Inspeccionar la evidencia

- `results/compatibility-matrix.json`: matriz normalizada pass/partial/fail.
- `results/producer-drift.json`: chequeos de invariantes para las salidas de FastAPI y SpringDoc.
- `results/linter-matrix.json` y logs `redocly`/`spectral`: evidencia de lint.
- `results/renderer-smoke.json` y capturas: evidencia de renderers.
- `results/generator-matrix.csv` y logs de generadores: evidencia de parser/codegen.
- `results/versioning-matrix.csv` y `results/diffs/*.patch`: evidencia de breaking changes v1/v2 en SDKs.
- `results/sdk-diff-summary.json`: conteo compacto de líneas añadidas/eliminadas.
- `results/openapi-version-toolchain-matrix*.svg`: matriz visual publicable generada desde JSON.

## Ejemplo de CI

`github_actions_lint.yml` es un workflow listo para copiar. Aunque el nombre histórico diga lint, valida mucho más: fixtures, ambos linters, smoke tests de renderers, exportación FastAPI, verificación SpringDoc, matrices de generadores, diffs de SDK y assets de la matriz. Sube `results/` como artifact en vez de pegar logs en la documentación.

## Notas y límites

- `openapi.yaml` es una copia de conveniencia de `fixtures/openapi-3.1.yaml` para herramientas que esperan un spec en la raíz.
- Los directorios de SDKs generados no se conservan. Regeneralos con los scripts; los patches compactos quedan como evidencia.
- Que un renderer pase el smoke test significa que el fixture fue visible en una ejecución concreta de Chrome headless. No certifica todas las capacidades OpenAPI.
- El fixture contiene edge cases a propósito. No copies su operación deprecada, la migración de decimal como string ni las operaciones exclusivas de 3.2 a producción sin comprobar tus consumidores.
