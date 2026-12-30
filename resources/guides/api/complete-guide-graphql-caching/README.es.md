# Caching en GraphQL — laboratorio companion ejecutable

Código companion de la guía de StackPractices [Guía completa de caching en GraphQL](https://stackpractices.com/es/guides/complete-guide-graphql-caching/).

Este repositorio es un laboratorio reproducible, no una colección de snippets para copiar. Mide cómo las cache keys y la ubicación del cache en GraphQL cambian el trabajo de base de datos, la frescura de las respuestas y el aislamiento entre usuarios.

## Qué demuestra el laboratorio

- DataLoader reduce el trabajo N+1 dentro de una request, pero no comparte resultados entre requests.
- Un cache Redis de resultados de operaciones comparte resultados entre requests solo cuando la key contiene todas las dimensiones que pueden cambiar la respuesta. Según el dato, esas dimensiones pueden incluir operación, variables normalizadas, tenant, locale, alcance de identidad y versión de datos.
- Las persisted queries sobre HTTP GET permiten que nginx cachee respuestas GraphQL en el edge.
- Invalidar el cache del servidor no purga un cache HTTP independiente. El edge sigue sirviendo la respuesta vieja hasta que expira su propio TTL.
- Una key que omite tenant o alcance de usuario puede servir la respuesta de un usuario a otro.

La medición base del 2026-12-30 es determinista para amplificación de trabajo: 62 operaciones de base de datos sin cache, 24 con DataLoader y 5 con DataLoader más Redis para las mismas 12 lecturas de catálogo. El arm edge produjo 8 hits de cache en nginx. Las latencias están en los artefactos, pero son tiempos locales de contenedores, no benchmarks de producción.

## Requisitos

- Docker Desktop con Docker Compose
- Node.js 22.18.0 o superior para tests locales
- Sin base de datos externa ni servicios cloud

Todas las imágenes de contenedor están pineadas por digest en `docker-compose.yml` y `Dockerfile`.

## Inicio rápido

```bash
npm ci
npm test
npm run evidence
```

`npm run evidence` compila el laboratorio, levanta tres variantes GraphQL, Redis y el cache edge nginx, ejecuta el harness de medición, renderiza los gráficos y verifica los oráculos. Al terminar, baja el proyecto Compose.

Comandos individuales útiles:

```bash
npm run measure       # requiere los servicios Compose en ejecución
npm run build:charts  # renderiza gráficos SVG desde results/*.json
npm run verify        # verifica los oráculos de medición
```

## Servicios

| Servicio | Puerto | Propósito |
| --- | ---: | --- |
| `app-none` | 4100 | GraphQL sin cache del lado servidor |
| `app-dataloader` | 4101 | GraphQL con DataLoader por request |
| `app-redis` | 4102 | GraphQL con DataLoader más Redis |
| `edge` | 8080, 8081 | Cache HTTP nginx delante de la variante Redis; 8081 es el server block idéntico sin `proxy_cache_lock` |
| `redis` | interno | Cache compartido y estado de invalidación |

## Dataset y workload deterministas

El dataset seed contiene seis productos, seis categorías y dos usuarios en tenants diferentes. `src/data.mjs` es todo el dataset; no hay fixtures ocultos. El workload de catálogo ejecuta 12 lecturas con cuatro combinaciones de `first` y `locale`. Las combinaciones repetidas hacen visible el comportamiento del cache, mientras las combinaciones distintas muestran por qué las variables normalizadas pertenecen a la key.

El workload de seguridad consulta `viewer` como dos usuarios. El modo vulnerable limita la key solo por operación. El modo corregido incluye tenant y alcance de identidad privada.

El workload de invalidación cambia el producto `1` de precio 79 a 101 y luego muestrea el cache del servidor y el edge cada 100 ms durante 5,2 segundos. Fresco significa que el precio del primer producto es 101.

El workload de stampede lanza doce GETs idénticos con persisted query de forma concurrente contra la key fría de `first=6`, `locale=es`, una vez a través del servidor edge con `proxy_cache_lock on` y otra a través de un server block de nginx idéntico con el lock eliminado y su propia zona de cache. Hay una instrumentación deliberada que debe leerse como parte de la metodología: la query de lista de productos del catálogo lleva un delay deliberado de 50 ms durante este experimento (`catalogDelayMs`). Sin ese delay, una lectura fría resuelve en unos dos milisegundos y doce requests en loopback apenas llegan a solaparse, así que la ventana del stampede sería invisible sin importar la configuración del proxy. El delay se aplica solo a los misses de cache, nunca a los hits, y el harness lo resetea junto con el resto del estado del laboratorio.

## Artefactos generados

Todos los outputs se escriben en `results/`:

| Artefacto | Contenido |
| --- | --- |
| `cache-matrix.json` / `.csv` | Operaciones de base de datos, variantes de cache key, respuestas sin origen, latencia y hits de edge por arm |
| `invalidation-timeline.json` / `.csv` | Muestras fresh/stale de los caches de servidor y edge después de una mutación |
| `security-isolation.json` | Resultados de aislamiento con keys vulnerables y corregidas |
| `redis-keyspace.json` | Snapshot de `SCAN` en Redis con la cardinalidad de keys de resultados de operación y entidades de categoría |
| `stampede-collapse.json` | Estados de GETs concurrentes contra una key fría, conteo de hits/misses del edge y operaciones de base de datos del origen para los brazos con y sin lock |
| `edge-http-transcript.json` / `.txt` | Observaciones HTTP reales del edge para un GET persisted-query frío, su repetición y un POST viewer con credenciales |
| `request-log.csv` | Observaciones sanitizadas de estado del cache HTTP; sin cookies, tokens ni payloads de usuario |
| `manifest.json` | Timestamp de medición, propiedades del host, runtime, versiones de dependencias, imágenes y comandos de reproducción |
| `oracle-results.json` | Resultados pass/fail de los oráculos de verificación |
| `graphql-*.svg` | Gráficos bilingües desktop y mobile generados desde los datos medidos |

## Contrato de verificación

`npm run verify` falla salvo que se cumpla todo esto:

1. Las cantidades medidas de queries son 62, 24 y 5 para sin cache, DataLoader y Redis.
2. El arm edge registra al menos ocho hits de cache HTTP.
3. La transcripción edge muestra el primer GET persisted-query público fallando con dos operaciones de base de datos en origen y su repetición acertando con cero, mientras el POST viewer con credenciales lleva `no-store` y `Vary: Authorization`.
4. La invalidación event-driven y versionada deja el cache del servidor fresco casi de inmediato, mientras el edge permanece stale hasta su propia ventana de expiración.
5. El keyspace de Redis contiene cuatro keys de resultados de operación y cinco keys de entidades de categoría después del workload edge.
6. Doce GETs concurrentes contra una key fría del edge colapsan en un miss de edge, once hits y dos operaciones de base de datos del origen.
7. La key vulnerable de viewer se comparte entre usuarios y la key corregida no.

Los archivos viejos de snippets sin tests fueron retirados. La implementación ejecutable ahora vive en `src/`, con tests de regresión en `tests/`.
