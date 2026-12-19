# Estrategia de documentación técnica — Companion

Evidencia y herramientas reproducibles de la guía [Estrategia de documentación técnica](https://stackpractices.com/es/guides/technical-documentation-strategy-guide/) en StackPractices.

Este companion no es un paquete de plantillas. Contiene una auditoría local de deriva documental, un guard para pull requests, un fixture determinista, un control plane de CI copiable y el dataset de repositorios públicos detrás de los gráficos de la guía.

## Estructura

| Ruta | Qué contiene |
|---|---|
| `docs_drift_audit.py` | Auditoría de un repo git local: co-cambio código/docs, resolución de ownership, edad de archivos e inventario obsoleto. Python solo con stdlib. |
| `docs_pr_guard.py` | Check de pull request que falla cuando cambian archivos fuente sin tocar documentación fuera de release notes. |
| `examples/control-plane/` | `CODEOWNERS`, workflow de GitHub Actions y layout del toolkit listos para copiar en un repositorio de servicio. |
| `scripts/build_fixture_repo.py` | Construye el repositorio fixture determinista usado en la guía. |
| `scripts/collect_public_docs_drift.py` | Recrea el dataset público de GitHub mediante la REST API. |
| `scripts/render_docs_drift_charts.py` | Genera los SVG bilingües desktop y móvil desde los CSV. |
| `data/` | Manifiesto de repositorios, CSV resumen, filas de PRs, muestra de inventario, depuración de colección y metodología. |
| `evidence/fixture-audit-output.txt` | Salida textual estable producida al ejecutar la auditoría sobre el fixture. |
| `results/` | Evidencia SVG generada que usa la guía. |
| `tests/` | Suite pytest de la auditoría, el guard, el fixture, los helpers del dataset, el renderer y la sincronización del control plane. |

Los archivos antiguos `readme-template.md`, `adr-template.md` y `runbook-template.md` ahora son punteros a los recursos mantenidos del sitio. Se conservan solo para que enlaces antiguos a esta carpeta no lleven a plantillas duplicadas y engañosas. `codeowners-example` y `stale-docs-check.sh` también quedan superados por el ejemplo de control plane y la CLI de auditoría; se conservan como archivos legacy de compatibilidad, no como el camino recomendado.

## Audita un repositorio

Requisitos: Python 3.10+ y git. Las herramientas usan solo la biblioteca estándar de Python.

```bash
python docs_drift_audit.py --repo /ruta/al/servicio --since-days 180 --stale-days 180
```

Para salida machine-readable:

```bash
python docs_drift_audit.py --repo /ruta/al/servicio --format json --output docs-drift-report.json
```

Para un check de pull request, ejecuta el guard contra el merge base:

```bash
python docs_pr_guard.py --repo /ruta/al/servicio --base origin/main
```

El guard es deliberadamente estricto. No sabe si un cambio de código afecta al comportamiento, a la operación o a interfaces públicas, y no acepta ediciones solo de release notes como mantenimiento de documentación narrativa o de referencia. Trata el primer despliegue como una señal de medición, acuerda cuándo es legítimo usar el bypass `docs-not-needed` y solo después convierte el check en obligatorio.

## Reproduce el resultado del fixture

```bash
python scripts/build_fixture_repo.py --output scratch/fixture-repo
python docs_drift_audit.py \
  --repo scratch/fixture-repo \
  --since-days 120 \
  --stale-days 180 \
  --as-of 2025-10-01T00:00:00Z
```

Salida esperada:

```text
Docs drift audit: scratch/fixture-repo
As of: 2025-10-01T00:00:00Z
Window: last 120 days; stale threshold: 180 days

Code/docs co-change
  commits analyzed: 4
  code commits: 3
  code+docs commits: 2 (66.7%)
  code+non-release docs commits: 1 (33.3%)

Documentation inventory
  files: 3
  release-note files excluded: 1
  owned: 2 (66.7%)
  stale: 1 (33.3%)

Needs attention
  README.md - stale 264d
  docs/guide.md - 61d, unowned
```

El fixture es sintético y determinista. Demuestra qué significan las mediciones; no es evidencia sobre una empresa real.

## Copia el ejemplo de control plane

`examples/control-plane/` contiene el setup mínimo enforceable:

```text
.github/CODEOWNERS
.github/workflows/docs-control.yml
.markdownlint-cli2.jsonc
tools/docs/docs_drift_audit.py
tools/docs/docs_pr_guard.py
```

Copia esas rutas en un repositorio de servicio, reemplaza los handles de equipo de ejemplo y crea una etiqueta `docs-not-needed`. La configuración de markdownlint desactiva las reglas de longitud de línea, HTML inline y H1 en la primera línea porque generan ruido evitable en documentación heredada; endurece la configuración si tu equipo ya tiene un estilo más estricto. El workflow hace cuatro cosas:

1. falla una pull request que cambia archivos fuente sin documentación salvo que tenga la etiqueta de bypass;
2. escribe un resumen de deriva documental en el job summary de GitHub Actions;
3. lintea la estructura Markdown con markdownlint-cli2 `0.24.2`;
4. comprueba enlaces Markdown con markdown-link-check `3.15.0` y ejecuta Vale `3.29.0` cuando el repositorio ya tiene `.vale.ini`.

No conviertas todos los lanes en bloqueantes el primer día. Mide primero el baseline y luego endurece los que tengan una tasa de falsos positivos operable por el equipo.

### Evidencia de ejecución real

El control plane se ejecutó en [docs-control-plane-demo](https://github.com/MathiasPaulenko/docs-control-plane-demo), un repositorio demo público de servicio cuyos archivos de control son copias byte-idénticas del ejemplo. Su historial de pull requests demuestra los tres estados diseñados:

- [La PR #1](https://github.com/MathiasPaulenko/docs-control-plane-demo/pull/1) cambió fuente sin documentación — el guard falló (`evidence/ci-guard-failure-pr1.txt` es la salida exacta del job);
- [La PR #2](https://github.com/MathiasPaulenko/docs-control-plane-demo/pull/2) falló igual, y luego la etiqueta `docs-not-needed` relanzó el workflow: el paso del guard se omitió mientras la medición de deriva sí se ejecutó;
- [La PR #3](https://github.com/MathiasPaulenko/docs-control-plane-demo/pull/3) cambió fuente y runbook juntos — el guard pasó y el paso de medición escribió `evidence/ci-drift-report-pr3.txt` en el resumen del job.

GitHub borra los logs de ejecución a los 90 días. `evidence/ci-run-metadata.json` mapea cada salida capturada a su id y URL de corrida, y las capturas de página completa de las dos vistas de job clave están versionadas junto a los excerpts de texto.

## Dataset público

La instantánea medida es de 2026-12-19. Para cada repositorio, el collector inspeccionó la rama por defecto mediante la GitHub REST API, muestreó hasta 35 PRs de código mergeados significativos dentro de una ventana de 60 candidatos ordenada por tiempo de creación inmutable en los 90 días anteriores y muestreó hasta 30 archivos documentales mantenidos distribuidos uniformemente en el inventario ordenado dentro del repo después de excluir release notes detectadas.

| Repositorio | Arquetipo | Archivos docs | Co-cambio crudo | Co-cambio fuera de releases | Docs sin cambios en 180+ días | Docs con owner |
|---|---|---:|---:|---:|---:|---:|
| backstage/backstage | monorepo de plataforma in-tree | 805 | 30,0% (6/20) | 30,0% (6/20) | 46,7% | 100,0% |
| django/django | documentación de framework in-tree | 282 | 34,3% (12/35) | 5,7% (2/35) | 46,7% | 0,0% |
| fastapi/fastapi | documentación multilingüe in-tree | 1.707 | 80,0% (12/15) | 26,7% (4/15) | 10,0% | 0,0% |
| grafana/grafana | monorepo de producto in-tree | 948 | 2,9% (1/35) | 2,9% (1/35) | 23,3% | 99,2% |
| hashicorp/terraform | documentación in-tree limitada | 25 | 0,0% (0/35) | 0,0% (0/35) | 100,0% | 100,0% |
| kubernetes/kubernetes | documentación separada | 149 | 0,0% (0/35) | 0,0% (0/35) | 86,7% | 100,0% |
| react/react | documentación separada | 125 | 2,9% (1/35) | 2,9% (1/35) | 80,0% | 0,0% |
| microsoft/vscode | documentación separada | 72 | 0,0% (0/35) | 0,0% (0/35) | 50,0% | 0,0% |

Léelo como una comparación de formas de repositorio, no como una tabla de clasificación de calidad documental. Los proyectos con documentación separada mantienen la mayoría de sus docs de usuario fuera, así que un co-cambio bajo dentro del repo es esperable. La separación de release notes también importa: FastAPI cae de 80,0% de co-cambio crudo a 26,7% fuera de release notes, y Django de 34,3% a 5,7%. Ni siquiera la tasa fuera de releases prueba que se actualizara el documento correcto, y muchos cambios de código legítimamente no necesitan documentación. El método completo y las limitaciones están en `data/docs-drift-methodology.json`.

## Regenera el dataset y los gráficos

El collector necesita `GITHUB_TOKEN` o una GitHub CLI autenticada:

```bash
python scripts/collect_public_docs_drift.py --as-of 2026-12-19T03:47:48Z
python scripts/render_docs_drift_charts.py
```

Omite `--as-of` para una medición nueva. Reutilizar el timestamp original preserva la ventana y la aritmética de edad, pero no puede recrear exactamente los árboles de los repositorios porque las ramas por defecto siguen moviéndose; los CSV versionados son la instantánea congelada. El archivo de metodología conserva la fecha de medición, la ventana, las reglas de muestreo y las limitaciones; el renderer de gráficos lee esa fecha en lugar de hardcodearla.

## Ejecuta los tests

```bash
python -m pytest -q tests
```

La suite verifica las métricas de auditoría, el guard de pull requests, la reconstrucción del fixture, los helpers de muestreo del dataset, la generación de SVG y la sincronización byte a byte entre el toolkit canónico y el ejemplo copiable de control plane.

Guía de origen: https://stackpractices.com/es/guides/technical-documentation-strategy-guide/
