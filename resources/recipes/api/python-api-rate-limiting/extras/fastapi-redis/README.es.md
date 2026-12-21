# Rate Limiting con FastAPI y Redis — Extra

Implementaciones con Redis migradas desde la recipe retirada de FastAPI/Redis. Complementan el companion principal, centrado en el cubo en memoria y el ejemplo de Flask.

## Contenidos

| Archivo | Descripción |
| --- | --- |
| `sliding_window.py` | Limitador de ventana deslizante con sorted sets de Redis |
| `redis_token_bucket.py` | Token bucket atómico con script Lua de Redis |
| `fixed_window.py` | Limitador de ventana fija con `INCR` de Redis |
| `middleware.py` | Middleware de FastAPI, decorador por endpoint y app ejecutable |
| `test_rate_limiting.py` | Tests unitarios de los tres limitadores con fakeredis |

## Ejecución

```bash
pip install fastapi redis uvicorn fakeredis pytest
uvicorn middleware:app --reload
pytest test_rate_limiting.py -v
```

La app espera Redis en `localhost:6379`. Los tests usan fakeredis y no necesitan un servidor Redis.

## Trade-offs de los algoritmos

| Algoritmo | Ráfagas | Precisión | Operaciones Redis |
| --- | --- | --- | --- |
| Ventana deslizante | Sin ráfagas | Alta | Pipeline ZSET |
| Token bucket | Ráfagas hasta la capacidad | Media | Script Lua |
| Ventana fija | Ráfagas dobles en el reinicio | Baja | INCR + EXPIRE |

## Fuente

- [Python API Rate Limiting with Token Bucket — StackPractices](https://stackpractices.com/recipes/python-api-rate-limiting/)
- [Rate Limiting de API en Python — StackPractices](https://stackpractices.com/es/recipes/python-api-rate-limiting/)
