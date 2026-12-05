# Laboratorio de solapamientos, misfires y duplicados en APScheduler

Companion ejecutable de la receta de StackPractices en <https://stackpractices.com/es/recipes/python-schedule-periodic-tasks/>.

No es un tutorial de triggers. Es un laboratorio pequeño para APScheduler 3.x: reproduce ejecuciones solapadas, comportamiento de catch-up tras reinicio, schedulers duplicados en dos procesos y deriva de definiciones de jobs entre reinicios. Los JSON de salida están incluidos para poder revisar los números de la receta en vez de creerlos por fe.

## Archivos

| Archivo | Descripción |
|------|-------------|
| `run_all.py` / `main.py` | Ejecuta todos los experimentos y escribe `outputs/experiment-metadata.json` |
| `overlap_experiment.py` | Compara `max_instances=1` y `max_instances=3` para un job que dura más que su intervalo |
| `misfire_experiment.py` | Mata y reinicia un scheduler con job store SQLite; compara `coalesce` y `misfire_grace_time` |
| `duplicate_processes_experiment.py` | Arranca dos procesos scheduler alineados al mismo segundo y cuenta slots duplicados |
| `restart_safety_experiment.py` | Compara IDs autogenerados, IDs estables sin reemplazo y `replace_existing=True` |
| `production_scheduler.py` | Proceso scheduler dedicado con jobs persistentes, logs estructurados y heartbeat |
| `flask_app.py` | Endpoint Flask de salud que lee el heartbeat; deliberadamente no arranca un scheduler |
| `lab_common.py` / `lab_jobs.py` | Serialización de eventos y funciones importables compartidas |
| `outputs/overlap-terminal.txt` | stdout/stderr capturado de la corrida de solapamiento mostrada en la receta |
| `outputs/health-checks.json` | Respuestas capturadas de `/health/scheduler` con heartbeat fresco y viejo |
| `outputs/` | Eventos JSONL, resúmenes, logs y metadata generados por los experimentos |

## Setup

Probado con Python 3.12.10, APScheduler 3.11.3, SQLAlchemy 2.0.45 y Flask 3.1.2.

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Ejecutar el laboratorio

```bash
python run_all.py
```

La corrida completa tarda alrededor de un minuto porque los escenarios de misfire realmente detienen, esperan y reinician procesos scheduler. También podés ejecutar experimentos individuales:

```bash
python overlap_experiment.py
python misfire_experiment.py run
python duplicate_processes_experiment.py run
python restart_safety_experiment.py
```

## Último resultado medido

Medido el 2026-12-05 con Python 3.12.10 y APScheduler 3.11.3. Los timestamps exactos y PIDs cambian entre corridas; estos conteos son el comportamiento esperado con el harness pineado.

### Solapamiento dentro de un scheduler

Job cada 1 segundo, duración 2,5 segundos, medido durante 8,4 segundos:

| Configuración | Submissions aceptadas | Rechazadas por `max_instances` | Ejecutadas | Concurrencia máxima |
|---|---:|---:|---:|---:|
| `max_instances=1` | 3 | 5 | 3 | 1 |
| `max_instances=3` | 8 | 0 | 8 | 3 |

### Runs perdidos después de un crash

Intervalo de 2 segundos, job store SQLite persistente, reinicio 5,5 segundos después del primer run time perdido:

| Configuración | Ejecuciones catch-up | `EVENT_JOB_MISSED` | Batch submitted más grande |
|---|---:|---:|---:|
| `coalesce=True`, grace 10s | 1 | 0 | 1 |
| `coalesce=True`, grace 1s | 0 | 1 | 1 |
| `coalesce=False`, grace 10s | 3 | 0 | 3 |
| `coalesce=False`, grace 1s | 0 | 3 | 3 |

`EVENT_JOB_SUBMITTED` no alcanza para diagnosticar el resultado. En los casos `coalesce=False`, el primer batch submitted contiene tres run times candidatos; `EVENT_JOB_EXECUTED` y `EVENT_JOB_MISSED` muestran qué pasó con cada uno.

### Schedulers duplicados

Dos procesos independientes se alinearon al mismo segundo inicial. Ambos ejecutaron el mismo job lógico seis veces: 6/6 slots programados fueron ejecutados por los dos PIDs.

### Definiciones de jobs seguras ante reinicios

Dos arranques contra el mismo job store SQLite:

| Estilo de registro | Filas tras boot 1 | Filas tras boot 2 | Resultado |
|---|---:|---:|---|
| ID autogenerado | 1 | 2 | se acumulan definiciones duplicadas |
| ID estable, sin reemplazo | 1 | 1 | el segundo boot lanza `ConflictingIdError` |
| ID estable, `replace_existing=True` | 1 | 1 | una única definición se actualiza limpiamente |

## Topología con scheduler dedicado

Ejecutá el scheduler como proceso propio:

```bash
python production_scheduler.py
```

En otra terminal, arrancá la app web:

```bash
python flask_app.py
```

Después revisá `http://localhost:5000/health/scheduler`. El proceso web no es dueño de un scheduler. Solo lee el heartbeat escrito por el scheduler dedicado, así que escalar la app web a varios workers no multiplica jobs.
