# Pytest xdist en CI: laboratorio de suites en producción

Companion de [Pytest xdist en CI: laboratorio de suites en producción](https://stackpractices.com/es/guides/complete-guide-pytest-production/).

Este repositorio no es una colección de snippets copiables. Es una suite pytest controlada para medir lo que ocurre cuando una suite se convierte en infraestructura de CI: coste de arranque de xdist, desequilibrio de scheduling, fixtures de sesión duplicados, overhead de cobertura, slicing por markers, coste de collection, comportamiento de cache y colisiones por puertos, archivos y bases SQLite compartidas.

## Contenido

| Ruta | Propósito |
| --- | --- |
| `suite_lab/generate_suite.py` | Genera las suites controladas unitarias, de E/S, con setup costoso y de colisiones |
| `suite_lab/benchmark.py` | Ejecuta benchmarks repetidos de pytest en subprocesos y escribe datasets JSON/CSV |
| `suite_lab/collision_demo.py` | Captura los fallos por recursos compartidos y la corrección con namespace por worker |
| `suite_lab/cache_demo.py` | Demuestra `--lf` con un test fallido ya reparado |
| `suite_lab/render_figures.py` | Renderiza los gráficos SVG localizados que usa la guía |
| `suitepkg/` | Paquete de trabajo determinista ejercitado por los tests generados |
| `examples/xdist_safe_conftest.py` | Patrón mínimo de fixtures con namespace por worker |
| `examples/pytest.ini` | Configuración pytest estricta usada como baseline de producción |
| `examples/github-actions-pytest.yml` | Workflow de CI con slice rápido en PR y suite completa |
| `data/` | Artefactos medidos de benchmark, cobertura, markers, collection, colisiones y cache |
| `figures/` | Evidencia SVG generada, desktop/móvil y EN/ES |
| `tests/` | Tests del propio laboratorio |

## Inicio rápido

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest tests
python run_lab.py --repetitions 1
```

Usa `--repetitions 5` para reproducir el dataset de benchmark publicado. `run_lab.py` regenera la suite, ejecuta la matriz de benchmark, captura las demos de colisiones y cache, y renderiza las figuras. Usa `--hyperfine` si hyperfine está instalado y quieres regenerar el artefacto independiente de validación:

```bash
python run_lab.py --repetitions 5 --hyperfine --hyperfine-runs 10
```

## Qué se mide

- Tres formas de suite: trabajo unitario puro (240 tests), trabajo con E/S y módulos lentos (144 tests), y tests dependientes de un fixture de sesión costoso (96 tests).
- pytest serial frente a xdist con dos/cuatro workers y distribución `load`, `loadscope` y `loadfile`.
- Cobertura desactivada, line, branch, `sysmon` y combinaciones con xdist.
- Slicing fast-only frente a suite completa.
- Tiempo de collection con y sin un import deliberadamente costoso.
- Fallos reales de xdist por puertos fijos, rutas SQLite compartidas y archivos lock compartidos, seguidos de la versión con namespace.
- `--lf` reejecutando solo el test reparado.

El entorno medido queda registrado en `data/methodology.json`. El orden de las configuraciones de benchmark se mezcla de forma determinista dentro de cada repetición. `data/benchmark-runs.jsonl` y `data/coverage-runs.jsonl` conservan todas las repeticiones para los gráficos de dispersión, y `data/hyperfine-scaling.json` valida las filas principales de escalado con diez corridas de hyperfine. Los tiempos absolutos dependen de la máquina; la comparación útil es dentro del mismo harness y runner. El workflow de ejemplo mantiene serial el slice rápido de pull requests porque xdist solo ahorró unos 0.2s ahí en la ejecución publicada, mientras el job de suite completa opta explícitamente por cuatro workers.

## Seguridad de la demo de colisiones

`generated/collision/shared` está roto a propósito bajo xdist. No copies esos fixtures a una suite real. El patrón seguro está en `generated/collision/safe` y condensado en `examples/xdist_safe_conftest.py`.
