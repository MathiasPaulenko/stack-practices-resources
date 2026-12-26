# Rate Limiting de API en Python con Token Bucket — laboratorio companion

Companion ejecutable de la recipe de StackPractices. Un núcleo token bucket
sobre Redis, conectado a Flask y FastAPI, más el harness que produce cada
número y transcripción que muestra la página.

## Estructura

- `token_bucket_redis.py` — el artefacto: token bucket atómico en Lua (reloj
  `TIME` de Redis, coste, remaining, retry-after), variantes sync y async,
  política fail-open / fail-closed.
- `examples/flask_example.py` — integración Flask (decorador, ProxyFix, hash de API keys).
- `examples/fastapi_example.py` — integración FastAPI (dependency, notas de proxy en uvicorn).
- `memory_bucket.py` — variante en memoria para desarrollo; se usa para demostrar
  la multiplicación por workers, no es recomendable en producción.
- `naive_bucket.py` — el limitador roto de read-modify-write, solo para el experimento de carrera.
- `run_evidence.py` — harness de evidencia: transcripción de ráfaga/headers, matriz
  de carrera, comparación multiworker, simulacro de caída de Redis, spoofing de XFF
  bajo tres configuraciones de proxy de uvicorn, sondas de cuenta atrás de retry-after,
  timeline de entrelazado de la carrera.
- `render_svgs.py` — renderiza las figuras SVG refill-countdown y race-timeline
  (desktop + mobile) a partir del JSON medido en `evidence/`.
- `test_rate_limiting.py` — suite pytest (los tests de integración se saltan si Redis no responde).
- `evidence/` — salidas de la última corrida del harness, con `manifest.json` (versiones, fecha).

## Ejecutarlo

```bash
pip install -r requirements.txt
docker compose up -d redis
python -m pytest test_rate_limiting.py -q
python run_evidence.py
python render_svgs.py   # opcional: regenerar las figuras SVG
```

`run_evidence.py` pausa y reanuda el contenedor de Redis para el simulacro de
caída; ejecútalo contra el compose del laboratorio, no contra un Redis que te importe.

## Metodología

Medido el 2026-12-26 en Windows 11, Python 3.15.2, Redis server 8.2.13
(Docker `redis:8.2-alpine`), redis-py 8.2.0, Flask 3.1.3, FastAPI 0.135.4 — ver
`evidence/manifest.json`. El experimento de carrera es asyncio en un solo
proceso, donde todas las lecturas llegan antes que cualquier escritura; el
exceso en producción varía con el timing, pero cualquier número por encima del
límite nominal es un limitador roto. Reejecutar el harness reproduce los
artefactos; los números que dependen del timing pueden variar.
