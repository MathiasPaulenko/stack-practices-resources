# Token Bucket por Clave y Variantes

Extras de la [receta de Rate Limiting](https://stackpractices.com/es/recipes/rate-limiting/): las piezas que van más allá de los buckets simples de la página. Todo aquí es en memoria y single-process — para despliegues multi-instancia usa las versiones Redis de la receta y del [companion api-rate-limiting](../../api-rate-limiting/).

## Qué incluye

| Archivo | Qué añade sobre el bucket básico de la receta |
|---------|-----------------------------------------------|
| `per_key_token_bucket.py` | `RateLimiter` que gestiona un bucket por API key/usuario/IP, `configure()` por clave y un `consume()` bloqueante para workers en segundo plano |
| `tiered_rate_limiter.py` | Rates free/pro/enterprise por clave, con reconfiguración cuando una clave cambia de tier |
| `queued_rate_limiter.py` | Variante de cola y drenado: en vez de rechazar el exceso de trabajo, un hilo worker lo consume al rate configurado — la forma correcta para batch jobs y webhooks salientes, incorrecta para rutas de peticiones entrantes |
| `test_variants.py` | Suite pytest: capacidad de ráfaga, refill, consumo multi-token, bloqueo con timeout, independencia por clave, upgrades de tier, drenado de cola y backpressure |

## Inicio rápido

```bash
python per_key_token_bucket.py   # True / True
python tiered_rate_limiter.py    # True / True
python queued_rate_limiter.py    # [0, 1, 2]
python -m pytest test_variants.py -v
```

## Notas de uso

- **El `consume()` bloqueante es para workers, no para peticiones.** Una petición bloqueada retiene un hilo y una conexión; en rutas de peticiones usa `try_consume()` y devuelve 429.
- **Una cola llena es la señal de backpressure.** Cuando `submit()` devuelve False, el productor supera al ritmo de drenado — ese es el momento de escalar workers o desechar carga, no de agrandar la cola.
- **En memoria significa por instancia.** Estos buckets aplican el límite por proceso; N instancias detrás de un load balancer lo multiplican por N. Mueve el contador a Redis en cuanto exista una segunda instancia.
