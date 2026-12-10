# Laboratorio de control de jobs paralelos — Bash, xargs y GNU parallel

Código companion de la [receta de StackPractices](https://stackpractices.com/es/recipes/bash-parallel-job-execution/).

Esto no es una colección de snippets ilustrativos. Es un harness determinístico que mide cómo se comportan de verdad los batches paralelos en Bash una vez lanzados: qué cae en el joblog de GNU parallel cuando un job falla, se cuelga o muere; qué devuelve xargs realmente para cada modo de fallo; qué hacen los tres modos de resume sobre el mismo batch interrumpido; qué pasa con `--resume` cuando editas el archivo de entrada; y cuánto cuesta el requeue fijo contra un endpoint con rate limit comparado con backoff exponencial.

Todo lo que hay en `evidence/` es la salida cruda de corridas medidas dentro de la imagen Docker, capturadas el 2026-12-10. Nada está editado a mano.

## Requisitos

- Docker (cualquier versión razonablemente reciente), o
- una máquina Linux / WSL / macOS con `parallel`, `bash`, `xargs` de GNU, `timeout` y `awk`

Las versiones usadas para la evidencia commiteada están en `evidence/versions.txt`: GNU parallel 20221122, bash 5.2.15, findutils 4.9.0, coreutils 9.1, gawk 5.2.1 sobre Debian 12.

## Ejecutar toda la suite

```bash
docker build -t sp-parallel-lab .
docker run --rm -v "$PWD:/work" sp-parallel-lab bash -c \
  'cp -r /work /tmp/lab && cd /tmp/lab && rm -rf evidence && bash run-all.sh && mkdir -p /work/evidence && cp -r /tmp/lab/evidence/. /work/evidence/'
```

La copia a `/tmp/lab` es deliberada: los workers de los experimentos escriben concurrentemente en logs compartidos, y los appends concurrentes no son fiables en algunos sistemas de archivos montados (Docker Desktop en Windows/macOS). En Linux nativo basta con ejecutar `bash run-all.sh` directamente. La suite tarda unos dos minutos; la mayor parte son timeouts y sleeps de backoff intencionados.

En Windows (Git Bash) antepone `MSYS_NO_PATHCONV=1` al comando `docker run` para que la ruta del volumen no se reescriba.

## El harness

`flaky-worker.sh` es un worker cuyo comportamiento depende solo del nombre de la tarea, así cada corrida reproduce la misma evidencia:

| Tarea | Comportamiento |
|---|---|
| `ok-NN` | duerme 1s, sale 0 |
| `slow-NN` | duerme 2s, sale 0 |
| `fail-NN` | duerme 1s, sale 1 siempre |
| `heal-NN` | falla el primer intento, tiene éxito desde el segundo |
| `flaky-NN` | falla los intentos 1–2, tiene éxito en el intento 3 |
| `rl-NN` | falla los dos primeros contactos (caída transitoria), después solo acepta llamadas espaciadas al menos `RL_WINDOW` (4s) — si no, sale 42, el sustituto de HTTP 429 |
| `hang-NN` | duerme para siempre; lo mata `--timeout` |
| `bang-NN` | sale 255 |
| `sig-NN` | se mata a sí mismo con SIGKILL |

Cada tarea exitosa escribe `results/<task>.done`, lo que convierte "¿este job corrió de verdad?" en una pregunta de filesystem — la clave del experimento de corrupción de resume.

## Qué se mide

| Experimento | Script | Pregunta |
|---|---|---|
| Anatomía del joblog | `exp1-mixed-batch.sh` | ¿Qué cae exactamente en el joblog para éxito, fallo, timeout y jobs lentos? |
| Semántica de xargs | `exp2-xargs-semantics.sh` | ¿Qué exit status devuelve `xargs -P` ante salidas limpias, exit 1, exit 255 y muertes por señal — y cuántos jobs completan en cada caso? |
| Modos de resume | `exp3-resume-modes.sh` | ¿Qué hacen `--resume`, `--resume-failed` y `--retry-failed` sobre el mismo batch interrumpido — y qué pasa cuando editas el input antes de reanudar? |
| Backoff vs retries fijos | `exp4-backoff-vs-retries.sh` | Contra un endpoint con rate limit, ¿cómo comparan el requeue de `--retries` y el backoff exponencial en tasa de éxito final y tiempo total? |
| Recuperación de Ctrl+C | `exp5-interrupt-resume.sh` | ¿Qué estado deja un batch interrumpido con SIGINT y qué re-ejecuta realmente la recuperación con `--resume-failed`? |
| Dimensionado de timeout | `exp6-timeout-sizing.sh` | ¿Qué forma tiene la distribución de runtimes de un batch realista de 60 trabajos y dónde caen p50/p95/p99 cuando necesitas dimensionar `--timeout`? |

`run-batch.sh`, `retry-backoff.sh` y `xargs-result-files.sh` son los scripts de control reutilizables que los experimentos ejercitan — son el mismo código que se muestra en la receta.

`make_charts.py` regenera los SVG de evidencia de la receta desde los datos crudos de `evidence/`; `make_gif.py` renderiza el GIF de replay del joblog frame a frame desde las columnas de timing reales del joblog de exp1. Ambos escriben en la carpeta de assets del repo web cuando se ejecutan en la máquina del mantenedor — documentan cómo se produjeron los visuales, no son parte de la suite de evidencia.

## Mediciones principales (corrida commiteada)

- Los jobs matados por timeout caen en el joblog con **Exitval -1, Signal 15**; las filas del joblog se ordenan por momento de finalización, no por secuencia.
- `xargs -P`: exit 1 en un hijo → **123** y el batch continúa (5/6 hechos); exit 255 → **124** y el batch se trunca en silencio (2/6 hechos); SIGKILL → **125**, también truncado.
- `--resume` sobre un batch interrumpido re-ejecutó solo los jobs que nunca arrancaron y **saltó los fallos registrados**; `--retry-failed` hizo lo contrario; `--resume-failed` hizo ambas cosas. Medido como tres estados finales disjuntos del mismo batch congelado.
- Insertando un job urgente al principio del input antes de `--resume-failed`: el job urgente **nunca se ejecutó** (sin fila en el joblog, sin archivo de salida) mientras parallel salía 0, y un job ya terminado corrió dos veces.
- Requeue fijo contra el endpoint con rate limit: gaps medidos de ~1s, todos los reintentos dentro de la ventana de cooldown, **0/6 tareas exitosas en 6s**. Backoff 2/4/8s: gaps medidos de 3s/5s, **6/6 exitosas en 18s**.
- SIGINT a mitad de batch: los jobs matados en vuelo no dejan ninguna fila en el joblog; parallel sale 255; la pasada de recuperación ejecutó exactamente los 8 jobs que no habían completado.
- Distribución de runtimes del batch de dimensionado de 60 trabajos: **p50 1.3s, p95 4.0s, p99 6.5s**, máx 6.5s — un grueso rápido, una banda media y una cola de tres trabajos, que es lo que un tope de timeout tiene que superar.

## Salvedades de interpretación

Son batches pequeños controlados en un contenedor Debian, diseñados para que la planificación sea reproducible. Miden semántica — qué fila aparece, qué exit code vuelve, qué job se salta — no throughput. Los tiempos de ejecución se mueven un segundo o dos entre corridas; los resultados semánticos no. GNU parallel es software versionado: comprueba `parallel --version` antes de asumir que los números se transfieren a otra release.
