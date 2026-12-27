# Cachear respuestas HTTP con httpx — Archivos complementarios

Evidencia ejecutable de la receta
[Cachear respuestas HTTP con httpx en Python](https://stackpractices.com/es/recipes/python-httpx-cache-responses/).

Este companion cumple dos funciones:

1. entrega un cliente copiable de `hishel` para código httpx sync y async;
2. reproduce la comparación medida entre `hishel` y `httpx-cache`, incluida la prueba de incompatibilidad de CacheControl.

`cachecontrol` está pineado solo para reproducir esa incompatibilidad. No forma parte del cliente recomendado.

## Archivos

- `cached_client.py` — factories copiables sync/async con `hishel`, almacenamiento SQLite, modo RFC 9111 y valores seguros para caché compartida.
- `cache_lab.py` — harness determinista de comparación. Usa `httpx.MockTransport`, así que no necesita ningún servicio externo.
- `make_charts.py` — genera los SVG localizados desktop/móvil desde los JSONL medidos, sin valores hardcodeados.
- `example_sync.py` — ejemplo mínimo de hit/miss sync.
- `example_async.py` — ejemplo mínimo de hit/miss async.
- `example_overrides.py` — TTL por request y claves de caché por tenant.
- `example_memory.py` — configuración correcta de SQLite en memoria.
- `example_httpx_cache_delete.py` — borrado explícito de una entrada con httpx-cache.
- `example_replay.py` — graba una vez con `httpx-cache` y luego reproduce sin tocar el transport upstream.
- `tests/test_cached_client.py` — tests de regresión del cliente, ejemplos y resultado decisivo de la matriz.
- `tests/test_make_charts.py` — tests de contrato y discriminación de datos para los SVG generados.
- `outputs/` — salidas JSON/JSONL/texto generadas por el harness; `outputs/charts/` contiene los SVG listos para la página.
- `run_all.py` — regenera la matriz y los SVG, ejecuta los ejemplos y después corre los tests.

## Ejecutarlo

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt  # Windows
# .venv/bin/python -m pip install -r requirements.txt    # Linux/macOS
.venv/Scripts/python run_all.py                          # Windows
# .venv/bin/python run_all.py                            # Linux/macOS
```

Las líneas finales esperadas son:

```text
...........................                                              [100%]
27 passed in 1.75s
all steps passed
```

La duración de pytest cambia según la máquina; las partes estables son `27 passed` y `all steps passed`.

## Medición canónica

Medido el 2026-12-27 con Python 3.15.2 en Windows, usando:

- httpx 0.29.0
- hishel 2.1.0
- httpx-cache 1.2.0
- cachecontrol 0.15.0
- pytest 9.2.0

Las dos librerías pasan las comprobaciones controladas en modo RFC de hits frescos, revalidación ETag, `no-store`, respuestas sin headers de frescura, `Vary`, respuestas privadas autenticadas, redirects, streaming completo, claves por tenant y clientes async.

Una prueba separada muestra por qué el modo RFC debe ser explícito en Hishel 2.1.0: sin `rfc=CacheOptions(...)`, el modo default reutilizó respuestas `no-store` y privadas autenticadas, y sirvió el body inglés para una request `Accept-Language` en español a pesar de `Vary`.

La diferencia decisiva de este harness es la invalidación por métodos unsafe. Después de cachear `GET /item` y ejecutar `POST /item`:

- `hishel` pide el siguiente `GET /item` al origen (`get_after_post_from_cache=False`, dos GETs al origen).
- `httpx-cache` sirve la entrada vieja (`get_after_post_from_cache=True`, un GET al origen).

El resultado completo machine-readable está en `outputs/cache-matrix.json`; la evidencia por request está en `outputs/hishel-cases.jsonl` y `outputs/httpx-cache-cases.jsonl`. Los SVG de `outputs/charts/` se derivan de esa misma corrida.

## Prueba de CacheControl

`cache_lab.py` también reproduce por qué no puede funcionar el wiring viejo de httpx + CacheControl:

```text
cache_dir_error=TypeError: HTTPAdapter.__init__() got an unexpected keyword argument 'cache_dir'
mount_error=TypeError: Client.__init__() got an unexpected keyword argument 'mount'. Did you mean 'mounts'?
transport_error=AttributeError: 'CacheControlAdapter' object has no attribute 'handle_request'
```

`CacheControlAdapter` es un adapter de `requests`. Un transport de httpx tiene que implementar `handle_request` o `handle_async_request`.

## Redis

`hishel` también incluye `RedisStorage` detrás del extra `redis`. Ese backend encaja cuando varios procesos o máquinas comparten una caché. El harness canónico de este repositorio se mantiene offline a propósito y no exige un servidor Redis; trata la evicción/configuración de Redis como un tema de infraestructura, no como `SqliteStorage.max_size`.
