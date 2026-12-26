# Testing de carga de APIs con tráfico verificado en k6 — Recursos companion

Laboratorio ejecutable para la receta [Pruebas de carga k6 de API con tráfico verificado](https://stackpractices.com/es/recipes/load-testing-k6/).

Esto es un laboratorio cerrado, no una carpeta de ejemplos de sintaxis. Docker Compose levanta una API de práctica determinística, k6 aplica una mezcla ponderada de endpoints con escrituras autenticadas y `scripts/verify_lab.py` comprueba tasas, efectos de escritura, saturación del generador, código de salida por umbral y archivos de evidencia.

## Contenido

| Ruta | Qué hace |
|------|----------|
| `api/server.js` + `api/Dockerfile` | API de práctica determinística con lecturas, escrituras autenticadas, claves de idempotencia, latencia sembrada, inspección de estado, reset y control para degradar checkout |
| `docker-compose.yml` | API local más el runner `grafana/k6:2.4.0` fijado por digest |
| `traffic-mix.json` | Mezcla diseñada: tasas, proporciones, presupuestos p95 por ruta y límites de VUs |
| `suite.js` | Suite con forma de producción generada desde `traffic-mix.json` con escenarios constant-arrival-rate |
| `lib/auth.js`, `lib/endpoints.js`, `lib/metrics.js` | Login, contratos de endpoints, cabeceras de escritura y métricas custom de verificación |
| `users.csv` | Pool de 12 usuarios de práctica cargado con `SharedArray` |
| `smoke.js` | Gate de una iteración que demuestra target, auth, contratos y escrituras antes de una corrida de carga |
| `generator-probe.js` | Reproduce la saturación del generador cuando `maxVUs` es insuficiente |
| `threshold-probe.js` | Reproduce un incumplimiento de p95 por ruta y el código de salida 99 |
| `load-test-ci.yml` | Gate de GitHub Actions copiable para un repositorio con esta estructura |
| `scripts/verify_lab.py` | Reconstruye el laboratorio, ejecuta todos los experimentos, valida oráculos, regenera `evidence/` y renderiza las figuras |
| `scripts/render_evidence.py` | Renderiza figuras SVG de evidencia bilingües desktop/mobile desde `start-spacing.csv` y `write-distribution.csv` |
| `evidence/` | Salida medida de referencia de la última corrida verificada |
| `figures/` | Figuras SVG de evidencia generadas desde los datasets versionados |

## Ejecutarlo

Necesitas Docker con Compose y Python 3. No hace falta instalar k6 localmente; el contenedor de k6 forma parte del laboratorio.

```bash
cd resources/recipes/performance/load-testing-k6
python scripts/verify_lab.py
```

El verificador construye la API, ejecuta el gate smoke y la suite completa, analiza la salida JSON de k6, corre las sondas de generador y threshold, valida el estado de escrituras, reescribe `evidence/`, regenera `figures/` y detiene el proyecto Compose. Solo imprime `load-testing-k6 lab verified` cuando pasan todos los oráculos.

Para ejecutar manualmente la suite principal:

```bash
docker compose up -d --build --wait api
docker compose run --rm -e BASE_URL=http://api:4010 k6 run smoke.js
docker compose run --rm -e BASE_URL=http://api:4010 \
  k6 run --summary-export /work/evidence/suite-summary.json \
  --out json=/work/.lab/suite-points.jsonl suite.js
docker compose down --remove-orphans
```

## Qué demuestra el verificador

- La tasa medida entre llegadas de cada endpoint queda dentro del 1% de la tasa diseñada.
- La suite sale con 0, todos los checks en verde, cero requests HTTP fallidos y cero iteraciones descartadas.
- Reenviar la misma clave de idempotencia devuelve la misma escritura sin crear un segundo registro en el servidor.
- Reutilizar esa clave con el token de otro usuario se rechaza con 409 y no crea ninguna escritura.
- La corrida de referencia versionada deja conteos coincidentes de intentos y escrituras creadas en `evidence/write-safety-proof.json`: sin claves reenviadas, sin conflictos entre usuarios y con tráfico repartido entre 12 usuarios. Los totales exactos pueden moverse en el borde final de duración.
- En la sonda versionada de 50 iteraciones/s, el generador limitado descarta inicios planificados mientras el límite corregido no descarta ninguno; `evidence/generator-probe.json` registra los totales exactos. Los totales pueden moverse en uno en el borde final de duración, así que el oráculo es el comportamiento de drops, no un total fijo.
- Degradar checkout a unos 650 ms cruza `p(95)<450` en `http_req_duration{endpoint:checkout_write}` y k6 sale con 99.
- `evidence/verification-manifest.json` registra fecha de medición, versión de k6, versión de Docker, digests de imágenes, hashes de artefactos, comandos y caveats.

## Adaptarlo a un servicio real

Apunta `BASE_URL` a un servicio de staging solo después de sustituir login, usuarios, partición de datos, reglas de idempotencia y estrategia de reset por los controles equivalentes de ese servicio. Los endpoints `/__state`, `/__reset` y `/__control/*` pertenecen a la API de práctica; nunca los copies a un servicio de producción.

La API medida es pequeña y determinística a propósito. Valida la ingeniería del load test, no la capacidad de producción de ningún sistema real.
