# Guía de Selección de Bases de Datos NoSQL — Companion

Laboratorio reproducible de selección para la [Guía de Selección NoSQL](https://stackpractices.com/es/guides/nosql-database-selection-guide/) en StackPractices.com.

Este repositorio no intenta demostrar que un motor NoSQL es universalmente el más rápido. Produce un expediente de decisión que se puede inspeccionar: un workload envelope, disqualifiers explícitos, probes de acceso contra contenedores locales, una foto de precios versionada, una plantilla de ownership operativo y los resultados crudos usados en la guía.

## Qué incluye

| Ruta | Propósito |
|---|---|
| `workload-envelope.blank.yml` | Rellena esto primero para tu propia carga |
| `workload-envelope.example.yml` | Envelope del stream de actividad por tenant usado en la guía |
| `docker-compose.yml` | MongoDB 8.0, DynamoDB Local 3.1.0, Cassandra 5.0 y la imagen Python del runner |
| `bakeoff/run_access_probes.py` | Siembra eventos de tenants con distribución Zipf determinista y ejecuta cuatro probes de acceso en los tres motores |
| `cost-model/prices.json` | Foto de precios públicos con fecha, región y URLs de origen |
| `cost-model/calculate_costs.py` | Convierte el envelope en request units, infraestructura fija y puntos de cruce de coste |
| `cost-model/sensitivity.py` | Re-precifica la línea on-demand cambiando un input por vez (tamaño de item, proyección del GSI, fracción de lecturas fuertes, storage) |
| `scripts/generate_charts.py` | Gráficos de cruce de coste desde `cost-report.json` |
| `scripts/generate_skew_charts.py` | Gráficos de la distribución de skew por tenant reconstruidos desde el fixture de los probes |
| `scripts/generate_sensitivity_charts.py` | Gráficos tornado desde `cost-sensitivity.json` |
| `operational-ownership.template.md` | Matriz para asignar restores, upgrades, failover, hot partitions, reparación, accesos y billing |
| `decision-record.template.md` | Decision record copiable para la selección final |
| `results/example-decision-record.md` | Decision record completo del ejemplo de tenant activity stream |
| `results/` | JSON, CSV y SVG generados en la corrida registrada |
| `examples/` | Snippets pequeños por motor conservados como referencia; no son la evidencia de selección |

## Inicio rápido

Requisitos: Docker Desktop u otro runtime de Docker con Compose.

```bash
docker compose up -d mongo dynamodb-local cassandra
docker compose --profile runner build runner
docker compose --profile runner run --rm runner bakeoff/run_access_probes.py
docker compose --profile runner run --rm runner cost-model/calculate_costs.py
docker compose --profile runner run --rm runner cost-model/sensitivity.py
docker compose --profile runner run --rm runner scripts/generate_charts.py
docker compose --profile runner run --rm runner scripts/generate_skew_charts.py
docker compose --profile runner run --rm runner scripts/generate_sensitivity_charts.py
```

El primer arranque de Cassandra puede tardar uno o dos minutos. Compose espera los health checks de MongoDB y Cassandra antes de iniciar el runner.

El runner escribe:

- `results/access-probes.json` — resúmenes de probes, forma del dataset, evidencia de fit y caveats
- `results/probe-latencies.csv` — timings crudos del lado cliente para cada iteración
- `results/cost-report.json` — inputs de coste, breakdowns, puntos del sweep, cálculos de crossover y exclusiones
- `results/cost-crossover-*.svg` — gráficos generados desde `cost-report.json`, no ilustraciones dibujadas a mano
- `results/cost-sensitivity.json` — sensibilidad input por input del modelo on-demand de DynamoDB
- `results/cost-sensitivity-*.svg` — gráficos tornado generados desde `cost-sensitivity.json`
- `results/tenant-skew.json` — distribución rankeada de eventos por tenant del fixture determinista
- `results/tenant-skew-*.svg` — gráficos de skew reconstruidos con la misma `build_fixture()` que usan los probes

## Ejecutarlo con tu propia carga

Copia el envelope vacío y edítalo antes de correr nada:

```bash
cp workload-envelope.blank.yml workload-envelope.mine.yml
```

Luego pásalo al modelo de costes:

```bash
docker compose --profile runner run --rm runner cost-model/calculate_costs.py \
  --envelope workload-envelope.mine.yml \
  --output results/cost-report.mine.json
```

El harness de probes implementa la carga de eventos por tenant de la guía. Trátalo como harness de referencia: cambia el fixture, los probes y la amplificación de escritura para que coincidan con los access patterns de tu envelope. No uses los números incluidos como benchmark genérico.

## Qué muestra la corrida registrada

El fixture registrado usa 500 tenants, 20.000 eventos, payloads de 1,2 KB y un exponente Zipf de 1,1. El 1% más caliente de los tenants concentra el 41,42% de los eventos sembrados. Cada probe ejecuta 300 iteraciones por motor.

La comparación útil no es la pequeña diferencia de latencia local. Es la evidencia de fit:

- MongoDB sirve las lecturas por tenant/tiempo y la investigación por tipo desde formas de documento indexadas.
- DynamoDB Local sirve las mismas formas mediante diseño de claves más un GSI; en el servicio gestionado, ese índice añade coste de almacenamiento y escritura.
- Cassandra sirve el patrón de investigación escribiendo explícitamente una segunda tabla, así que el probe registra dos escrituras visibles por evento lógico.

DynamoDB Local no reproduce la latencia, throttling, particiones, replicación ni fallos de AWS. MongoDB y Cassandra corren como contenedores locales de un solo nodo, así que shard routing, repair, presión de compaction, failover y comportamiento multinodo quedan fuera del probe.

## Interpretación del modelo de costes

`calculate_costs.py` es conservador y explícito por diseño. Excluye labor, impuestos, planes de soporte, egress de red y créditos del free tier. La salida de DynamoDB provisioned incluye dos cotas:

PITR se mide sobre los datos de la tabla más los local secondary indexes. El GSI sigue en los cálculos ordinarios de storage y write units, pero no en el medidor de PITR porque el ejemplo no tiene local secondary indexes.

- media más 20% de headroom, útil cuando los picos son breves o auto scaling los absorbe;
- capacidad dimensionada al pico durante todo el mes, útil como cota superior.

Las líneas de MongoDB Atlas y Cassandra son estimaciones de tamaño fijo. No demuestran que esos clusters puedan sostener todos los puntos del sweep de escritura. Redimensiónalas cuando cambie el envelope.

## Limpieza

```bash
docker compose down -v
```

Esto elimina los contenedores locales y sus volúmenes.
