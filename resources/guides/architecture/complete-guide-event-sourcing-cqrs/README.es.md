# Laboratorio operativo de Event Sourcing + CQRS

Laboratorio companion de [Event Sourcing y CQRS: guía operativa de decisión](https://stackpractices.com/es/guides/complete-guide-event-sourcing-cqrs/).

No es una implementación copiable de un event store. Es un harness controlado para medir las preguntas operativas que deciden si event sourcing más CQRS merece la pena: coste de replay, cadencia de snapshots, latencia de append, reintentos por concurrencia optimista, lag de proyecciones, tiempo de rebuild y recuperación tras un crash del proyector.

## Contenido

| Ruta | Propósito |
| --- | --- |
| `docker-compose.yml` | Servicios single-node de PostgreSQL 16.16 y KurrentDB 26.0.4 |
| `schema.sql` | Event store de benchmark, sidecar de snapshots, checkpoint de proyección, read model y tabla de eventos procesados |
| `lab/workload.py` | Payloads deterministas, folding de streams y lógica de cadencia de snapshots |
| `lab/stores.py` | Adaptadores PostgreSQL y KurrentDB con appends por versión esperada |
| `lab/projection.py` | Proyección con checkpoint, consumidor idempotente, simulación de crash y rebuild |
| `lab/measure.py` | Matriz de benchmark, experimento de concurrencia, captura de lag, transcripciones y datasets |
| `lab/render_figures.py` | Figuras SVG localizadas usadas por la guía |
| `lab/visual_crash_demo.py` | Demo progresiva de recuperación de crash con oráculo de corrección integrado |
| `scripts/event-sourcing-crash-terminal.tape` | Guión VHS versionado de la captura de terminal |
| `scripts/render_crash_capture.py` | Pipeline de captura: health check de compose, corrida rápida del oráculo, render VHS, optimización MP4 y extracción del poster |
| `run_lab.py` | Entrada de reproducción con un comando |
| `data/` | Artefactos CSV/JSON medidos |
| `figures/` | SVGs EN/ES desktop/mobile generados |
| `captures/` | MP4 de terminal optimizado y frame poster del experimento de crash |
| `transcripts/` | Transcripción textual del experimento de crash naive frente a idempotente |
| `tests/` | Tests unitarios de payloads deterministas, folding, cadencia, estadística, figuras y oráculo visual de crash |

## Inicio rápido

```bash
docker compose up -d
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest tests
python run_lab.py --quick
```

Usa la matriz completa para el dataset publicado:

```bash
python run_lab.py
```

Regenera la captura de terminal con los servicios sanos y VHS/ffmpeg en PATH:

```bash
python scripts/render_crash_capture.py
```

En Windows, ejecútalo desde Git Bash para que `Set Shell "bash"` de la cinta resuelva a Git Bash y no a otro launcher de bash.

Para una reproducción limpia desde bases vacías, recrea primero los volúmenes de compose:

```bash
docker compose down -v
docker compose up -d
```

Los appends de KurrentDB son idempotentes cuando se repiten IDs de eventos. Por eso el harness reutiliza streams de benchmark completos, rechaza streams parciales y da un sufijo interno por ejecución a los streams efímeros de append/concurrencia. Ese sufijo no forma parte de los datos publicados.

## Qué se mide

- Replay de streams de 7, 123, 997 y 4.997 eventos.
- Payloads deterministas pequeños (256 bytes) y medianos (2.048 bytes).
- Sin snapshot y snapshots cada 20, 100 y 500 eventos.
- Appends con versión esperada en PostgreSQL y KurrentDB.
- Writers concurrentes que leen la misma versión, chocan y reintentan hasta converger.
- Un proyector PostgreSQL procesando una ráfaga en vivo con batch de 100.
- Rebuilds en frío para backlogs fijos con batch de 250.
- Un crash después de escribir el read model pero antes de escribir el checkpoint, comparando recuperación naive e idempotente.

Las mediciones de replay son en caliente: cada stream se lee una vez antes de las repeticiones medidas. Append y concurrencia usan streams nuevos. Las versiones exactas de máquina, clientes, Docker e imágenes están en `data/methodology.json`; semillas y constantes de la matriz en `data/manifest.json`.

## Mapa de datasets

| Artefacto | Significado |
| --- | --- |
| `data/replay-runs.csv` | Cada repetición medida de replay |
| `data/replay-latency.csv` | Mediana/p95 de carga por backend, payload, longitud y cadencia |
| `data/snapshot-sensitivity.csv` | Sensibilidad derivada por presupuesto de latencia y reducción de lectura |
| `data/append-runs.csv` | Cada medición de append de un evento |
| `data/append-latency.csv` | Resumen de latencia de append por backend |
| `data/concurrency-conflicts.csv` | Conflictos y reintentos con dos y ocho writers |
| `data/projection-lag.csv` | Lag muestreado mientras writer y proyector corren a la vez |
| `data/projection-lag-meta.json` | Tamaño de ráfaga, fin del writer, batch y tiempo de catch-up |
| `data/rebuild-times.csv` | Tiempos de rebuild en frío y throughput |
| `data/crash-comparison.json` | Resultados estructurados del crash naive/idempotente |
| `transcripts/projection-crash.txt` | Transcripción legible del mismo experimento |

## Límites del alcance

Los servicios son contenedores locales, inseguros y single-node. El experimento de proyección usa deliberadamente un único harness PostgreSQL para que las semánticas de crash y checkpoint sean comparables; no es un benchmark del motor de proyecciones de KurrentDB. Los snapshots viven en el mismo sidecar PostgreSQL para ambos backends y así mantener constante el formato. Los tiempos absolutos incluyen la frontera de red de Docker local y dependen de la máquina. Usa las formas, ratios y modos de fallo medidos dentro del harness, no como promesas de capacidad en producción.
