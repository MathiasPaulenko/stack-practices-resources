# Matrix de GitHub Actions con contenedores de servicio

Archivos complementarios de la receta de StackPractices
[github-actions-matrix-strategy](https://stackpractices.com/es/recipes/github-actions-matrix-strategy/).

Los workflows de `.github/workflows/` son los ejemplos copiables. GitHub solo ejecuta workflows ubicados en la raíz de un repositorio, así que las copias de verificación viven en [`../../../../.github/workflows/`](../../../../.github/workflows/) con nombres `verify-matrix-*`. Ejecutan las mismas definiciones de matrix y servicios contra el harness de esta carpeta.

## Archivos

| Archivo | Qué demuestra |
|---|---|
| `.github/workflows/matrix-services.yml` | Variante documentada: PostgreSQL y MySQL en una matrix, con un mapping `env` unido y health commands por motor |
| `.github/workflows/matrix-services-object.yml` | Variante más limpia: cada entrada de matrix transporta la definición completa del servicio como objeto |
| `.github/workflows/matrix-postgres-versions-dynamic.yml` | Versiones de PostgreSQL cargadas desde JSON, con una salida `count` que protege el caso de matrix vacía |
| `.github/supported-postgres-versions.json` | Eje de versiones consumido por el workflow dinámico |
| `test-services.js` | Prueba mínima de conexión a PostgreSQL y MySQL |
| `package.json` / `package-lock.json` | Harness Node reproducible usado por los workflows |
| `evidence/matrix-service-runs.json` | IDs de runs, conclusiones y extractos de logs de la verificación |
| `evidence/render-run-map.py` | Generador sin dependencias de los mapas SVG EN/ES |
| `evidence/matrix-service-step-timing.json` | Duraciones por paso de los jobs verificados, obtenidas de la API de GitHub Actions |
| `evidence/fetch-step-timing.py` | Fetcher reproducible que reconstruye el JSON de timings desde la API |
| `evidence/render-step-timing.py` | Generador sin dependencias de los gráficos SVG de timings EN/ES |

## Runs verificados

Los runs 50734975695 a 50735005867 se midieron el 2026-12-21 desde el commit `df5836f1aa0c62ce062cd7e9c87126563113b337`. La verificación de puertos aleatorios corrió el mismo día desde el commit `5a38336a28639926ffcbe9675053202f95c36db2`.

| Escenario | Run | Resultado | Qué demostró |
|---|---|---|---|
| Matrix con `env` unido | [50734975695](https://github.com/MathiasPaulenko/stack-practices-resources/actions/runs/50734975695) | success | PostgreSQL 16 y MySQL 8 quedaron healthy y aceptaron conexiones. El comando Docker también muestra el coste del patrón documentado: ambos contenedores reciben la unión de variables PostgreSQL y MySQL. |
| Matrix con objetos de servicio | [50734983218](https://github.com/MathiasPaulenko/stack-practices-resources/actions/runs/50734983218) | success | `services.db: ${{ matrix.service }}` fue aceptado en este run y cada contenedor recibió solo su propio mapping `env`. Los valores complejos de matrix siguen mal representados en el schema/editor, así que conviene tratarlo como comportamiento verificado, no como garantía documentada. |
| Versiones dinámicas de PostgreSQL | [50734991003](https://github.com/MathiasPaulenko/stack-practices-resources/actions/runs/50734991003) | success | PostgreSQL 15, 16 y 17 se expandieron desde JSON y las tres pruebas de conexión pasaron. |
| `env` legado como string | [50734998414](https://github.com/MathiasPaulenko/stack-practices-resources/actions/runs/50734998414) | failure | `env: ${{ matrix.db-env }}` con un string multilínea falla la validación del template: GitHub reporta el string como valor inesperado. |
| Matrix dinámica vacía | [50735005867](https://github.com/MathiasPaulenko/stack-practices-resources/actions/runs/50735005867) | failure | Un eje vacío sin guarda falla al evaluarse con `Matrix vector 'postgres-version' does not contain any values`; el job protegido quedó skipped. |
| Puertos aleatorios del host | [50741003454](https://github.com/MathiasPaulenko/stack-practices-resources/actions/runs/50741003454) | success | `job.services.db.ports[matrix.db-port]` resolvió el puerto asignado del host para PostgreSQL y MySQL, y ambas pruebas de conexión pasaron. |

## Uso

Copia `.github/`, `package.json`, `package-lock.json` y `test-services.js` en un repositorio Node.js y haz push. Si tu suite no usa Node, conserva las definiciones de servicios y sustituye `npm ci`/`npm test` por tu cliente o comando de tests de integración.

Los ejemplos usan puertos fijos del host porque cada job de matrix recibe su propio runner hospedado por GitHub. En runners self-hosted compartidos, los puertos aleatorios son más seguros. Publica solo el puerto del contenedor (`- ${{ matrix.db-port }}`) y lee el puerto asignado del host con `job.services.db.ports[matrix.db-port]`; el run de puertos aleatorios anterior verifica esa lectura heterogénea.
