# Guía de Diseño de APIs REST — Recursos Complementarios

Artefactos ejecutables de FastAPI detrás de la
[Guía de Diseño de APIs REST](https://stackpractices.com/es/guides/rest-api-design-guide/).

El harness integrado es `contract_app.py`: una mini API de Orders/Users cuyo
comportamiento en el cable se ejercita con tests y se exporta a
`results/wire-contract.json`. Los archivos antiguos de un solo tema siguen
sirviendo cuando quieres aislar una convención, pero la app de contrato es el
ejemplo canónico.

## Archivos

| Archivo | Qué demuestra |
|---|---|
| `contract_app.py` | Mini API integrada: envelope de error, idempotencia, lecturas/escrituras con ETag, paginación por cursor, headers de rate limit, headers de deprecación y request IDs |
| `verify_wire_contract.py` | Ejecuta la app real con un reloj determinista y escribe la transcripción verificada |
| `results/wire-contract.json` | Dieciocho escenarios request/response verificados que usa la guía |
| `test_wire_contract.py` | Tests de regresión del comportamiento del contrato |
| `openapi_snippet.yaml` | Fragmento de spec OpenAPI alineado con el contrato integrado |
| `verify_openapi_alignment.py` | Comprueba que la spec documenta los statuses y headers observados en la transcripción |
| `results/openapi-alignment.json` | Catorce comprobaciones correctas de alineación entre spec y transcripción |
| `render_rate_limit_evidence.py` | Genera los SVG de la línea temporal de rate limit desde la transcripción verificada |
| `results/assets/` | Assets SVG de evidencia generados y copiados al sitio |
| `error_envelope.py` | Ejemplo aislado de una forma de error consistente (`code`, `message`, `field`, `documentation_url`, `trace_id`) |
| `idempotency.py` | Ejemplo acotado de `Idempotency-Key` en `POST /v1/orders` |
| `etag_conditional.py` | Ejemplo acotado de `ETag` + `If-None-Match` |
| `rate_limit_headers.py` | Ejemplo acotado de `X-RateLimit-*` y `429` + `Retry-After` |
| `deprecation.py` | Ejemplo acotado de `Deprecation`, `Sunset` y `Link` |
| `cursor_pagination.py` | Ejemplo acotado de paginación por cursor |
| `request_id.py` | Ejemplo acotado de middleware `X-Request-ID` |

## Verificar el contrato

```bash
pip install -r requirements.txt
python -m pytest -q test_wire_contract.py
python verify_wire_contract.py
python verify_openapi_alignment.py
python render_rate_limit_evidence.py
```

Probado con Python 3.15 y las versiones fijadas de `requirements.txt`.

El script de verificación es determinista: ejecuciones repetidas producen el
mismo `results/wire-contract.json` byte por byte. Cubre:

- errores de validación `422` con un solo envelope y request ID propagado
- `201 + Location + ETag` al crear una orden
- replay idempotente con el mismo status, body, `Location` y `ETag`
- replay cuando el mismo JSON llega con las claves en otro orden
- `409` cuando la misma idempotency key llega con un body distinto
- `304` en una lectura condicional, conservando el validador
- una escritura `If-Match` correcta que rota el `ETag`, seguida por `412` en la escritura vieja
- una lectura posterior al rechazo que prueba que el estado nuevo sobrevivió
- paginación por cursor continuando en `usr_003` después de `usr_002`
- `429 + Retry-After` después de dos requests en la ventana determinista del demo
- `200` otra vez después del borde de reset documentado
- sintaxis de fecha `Deprecation` de RFC 9745, `Sunset` y `Link` al sucesor

## Ejecutarlo manualmente

```bash
uvicorn contract_app:app --port 8000

curl -i -X POST localhost:8000/v1/orders \
  -H "Idempotency-Key: 550e8400-e29b-41d4-a716-446655440000" \
  -H "Content-Type: application/json" \
  -d '{"customer_id":"usr_123","items":[{"sku":"PROD-001","quantity":2}]}'
```

Reintenta el mismo request con la misma key y el mismo body. El servicio
devuelve la respuesta `201` almacenada en vez de crear una segunda orden.
