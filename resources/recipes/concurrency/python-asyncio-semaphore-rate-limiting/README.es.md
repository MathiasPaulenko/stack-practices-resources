# Laboratorio de control de fan-out con asyncio.Semaphore

Código companion de la [receta de StackPractices](https://stackpractices.com/es/recipes/python-asyncio-semaphore-rate-limiting/).

No es una colección de snippets simulados sobre semáforos. Es un harness cliente/servidor local que mide qué cambia cuando el mismo workload se controla sin límite, con `asyncio.Semaphore`, `aiohttp.TCPConnector`, un `aiolimiter.AsyncLimiter` estricto y una cola acotada con worker pool.

## Requisitos

- Python 3.11+
- Dependencias en `requirements.txt`
- No llama a ninguna API ni servicio externo; los servidores son procesos locales de `aiohttp` en `127.0.0.1`

## Ejecutar todo el laboratorio

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python run_all.py
python make_charts.py
```

La ejecución tarda menos de un minuto en un escritorio normal. Gran parte de ese tiempo es intencional: el rate limiter estricto espacia los inicios en vez de terminar el lote lo antes posible.

`python semaphore_examples.py` ejecuta una smoke test pequeña del patrón canónico con semáforo, sin repetir toda la matriz.

## Qué se mide

| Experimento | Script | Pregunta |
|---|---|---|
| Matriz de control | `control_experiment.py` | ¿Cómo difieren fan-out ilimitado, semáforo, connector limit, rate limiter estricto, combinación y cola acotada en requests en vuelo, 429, duración, throughput, espera de adquisición y número de tasks? |
| Inversión de latencia | `latency_experiment.py` | ¿Un semáforo fijo sigue imponiendo la misma tasa de inicio cuando la latencia del endpoint pasa de 50 ms a 200 ms? |
| Memoria por creación de tasks | `memory_experiment.py` | ¿Un semáforo evita que `gather` cree una task por item de entrada? |
| Aislamiento ante host lento | `per_host_experiment.py` | ¿Qué pasa con un endpoint rápido cuando el trabajo lento se envía primero bajo un cupo compartido, semáforos por host o `TCPConnector(limit_per_host=5)`? |
| Conservación de permisos | `cancellation_experiment.py` | ¿Vuelven los permisos tras cancelación y excepciones? ¿Qué pasa con acquire manual, doble release y timeout de adquisición? |

Los eventos crudos de requests están en CSV bajo `outputs/`; las medianas y rangos agregados están en JSON. `outputs/run-log.txt` es la salida de consola exacta de la ejecución commiteada. `outputs/experiment-metadata.json` registra Python, plataforma, versiones de dependencias y metodología.

## Evidencia generada

`make_charts.py` lee los JSON agregados y el CSV crudo de eventos, y genera los SVG de `outputs/charts/` en inglés y español, en variantes desktop y móvil:

- `asyncio-semaphore-control-matrix*.svg`
- `asyncio-semaphore-rate-latency*.svg`
- `asyncio-semaphore-memory-tasks*.svg`
- `asyncio-semaphore-slow-host*.svg`
- `asyncio-semaphore-inflight-timeline*.svg`
- `asyncio-semaphore-acquire-wait*.svg`

Los gráficos son artefactos reproducibles, no ilustraciones dibujadas a mano.

## Caveats de interpretación

Son microbenchmarks locales. Sirven para comparar mecanismos bajo latencia controlada; no son promesas de throughput para una red de producción. El limiter estricto se configuró con un objetivo de 20 inicios/segundo, pero la tasa observada en la máquina Windows de prueba fue de unos 16 inicios/segundo por la temporización del scheduler. Eso es aceptable en un rate limiter —es un control de techo, no una garantía de throughput— y el artículo usa los valores medidos.

El experimento de memoria usa `tracemalloc`, así que mide allocations de objetos Python rastreados por el intérprete, no RSS total. El workload usa unidades de trabajo diminutas a propósito para aislar la creación de tasks y objetos de cola.
