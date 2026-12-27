# Laboratorio de políticas de fan-out asyncio

Evidencia companion de la receta de StackPractices
[Concurrencia asíncrona con asyncio.gather y TaskGroup](https://stackpractices.com/es/recipes/python-asyncio-gather-task-groups/).

Dos mitades:

1. **El artefacto** — `fanout.py`, cuatro políticas de fan-out copiables
   (`run_all_or_nothing`, `run_independent_batch`, `run_progressive`,
   `race_first_success`) sin dependencias fuera de la stdlib. Python 3.11+.
2. **La evidencia** — `fanout_lab.py`, un harness instrumentado que mide lo
   que el runtime hace de verdad cuando falla una task hija: el borrado del
   segundo error en `gather` por defecto, la cancelación de siblings y el
   coste del cleanup en `TaskGroup`, el comportamiento de los deadlines y la
   trampa de identidad de `as_completed` medida como matriz de subprocesos en
   Python 3.12, 3.13, 3.14 y 3.15.

## Inicio rápido

```bash
pip install -r requirements.txt
python run_all.py
```

`run_all.py` ejecuta el laboratorio (escribe `outputs/failure-cancellation.jsonl`,
`outputs/fanout-matrix.json` y `outputs/versions.json`), regenera los SVG de
la línea temporal en `outputs/charts/` y corre la suite de tests. Toda la
corrida tarda unos segundos; no hay acceso a red — cada task es un worker
sintético con `asyncio.sleep`.

## Estructura

- `fanout.py` — las cuatro políticas, byte-verbatim con la página de la receta.
- `example_*.py` — ejemplos de uso ejecutables, uno por política, más el
  chequeo de huérfanas. La suite ejecuta cada uno de principio a fin.
- `fanout_lab.py` — escenarios de medición. Los eventos llevan timestamp de
  `time.perf_counter` y se escriben como JSONL.
- `tests/test_fanout.py` — tests de regresión, escritos como
  `unittest.IsolatedAsyncioTestCase` para correr tanto con pytest como con
  unittest sin plugin de asyncio.
- `make_charts.py` — renderiza los SVG de la línea temporal de fallo y
  cancelación (EN/ES, desktop/móvil) desde los eventos medidos.
- `outputs/` — artefactos medidos. `fanout-matrix.json` lleva la metodología
  (intérprete, plataforma, fecha de medición); la fecha se estampa una vez y
  no se sobrescribe en re-corridas — borra el archivo para volver a medir.

## Sonda cross-version

`python fanout_lab.py versions` ejecuta solo la matriz de intérpretes. Cada
launcher (`py -3.12` … `py -3.15`) corre la misma sonda como subproceso; los
intérpretes ausentes se reportan como no disponibles, nunca se fabrican. La
sonda mide tres cosas por versión: si la iteración síncrona de `as_completed`
devuelve las tasks originales, si existe el iterador asíncrono y qué devuelve,
y si una segunda excepción en `gather` por defecto aparece en algún sitio
(no aparece, en ninguna versión sondeada).

## Notas de entorno

Las mediciones canónicas se tomaron en Windows 11 con los instaladores de
python.org; los tiempos de pared arrastran el jitter del timer de Windows
(granularidad de ±15 ms visible en los eventos crudos). La semántica de orden
y cancelación es la señal estable — trata los milisegundos exactos como una
corrida medida, no como una especificación.
