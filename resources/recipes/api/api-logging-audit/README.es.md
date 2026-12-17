# Eventos de auditoría de API — Companion verificado

Evidencia ejecutable de la receta de StackPractices [Eventos de auditoría de API: un contrato para FastAPI, Express y Spring](https://stackpractices.com/es/recipes/api-logging-audit/).

El repositorio demuestra una afirmación concreta: el mismo contrato `audit-event/1` puede emitirse desde FastAPI, Express y Spring Boot con los mismos campos, la misma redacción de secretos y salida JSONL canónica byte a byte idéntica para una matriz fija de peticiones.

## Inicio rápido

```bash
python -m pip install -r python/requirements.txt

cd node
npm install
cd ..

cd java
mvn package
cd ..

python scripts/run_harness.py
```

Resumen esperado de la corrida registrada:

```text
audit-trail verification report
PASS fixtures present: python, node and java JSONL fixtures exist
PASS scenario count: {'python': 4, 'node': 4, 'java': 4}
PASS schema validation: 12/12 events conform to audit-event/1
PASS cross-stack bytes: fixtures are byte-identical
PASS canonical storage encoding: 12/12 stored lines use canonical JSON encoding
PASS proxy client IP propagation: 12/12 events preserve the documented test client IP
PASS redaction: 12 redacted values, no fixture contains the submitted secrets
PASS action and outcome matrix: success, failure, denied and sensitive export events match the scenario matrix
PASS log-injection encoding: embedded newlines round-trip as JSON escapes inside single JSONL lines
PASS correlation propagation: 12/12 response headers and audit events preserve the submitted correlation IDs
PASS hash chain: 12/12 entries recompute and link correctly
size: events 506-742 bytes; stored entries 693-929 bytes
summary: 11 passed, 0 failed
```

El harness levanta cada API de demo con `AUDIT_TEST_MODE=true`. En ese modo el cableado de la aplicación inyecta un reloj fijo e IDs deterministas para que la evidencia sea estable entre corridas. El cableado de producción usa el reloj real y UUID aleatorios.

## Qué ejercita el harness

Cada stack recibe las mismas cuatro peticiones:

| Escenario | Evento esperado |
| --- | --- |
| `POST /orders/42/refund`, actor válido, reembolso aceptado | `orders.refund` / `success` con estado anterior y posterior |
| `POST /orders/42/refund`, actor válido, reembolso rechazado | `orders.refund` / `failure` |
| `POST /orders/42/refund`, llamante anónimo | `orders.refund` / `denied` |
| `GET /orders/42/export`, actor válido | `orders.export` / `success` |

Los cuerpos de las peticiones incluyen a propósito una contraseña y un token de sesión con forma de JWT dentro de la metadata del cliente. Son entradas de prueba para la frontera de redacción; nunca aparecen en los eventos registrados. Una nota de metadata también contiene un salto de línea embebido para demostrar que la serialización JSON evita que una línea de log falsificada entre en el stream JSONL.

## Archivos

| Ruta | Rol |
| --- | --- |
| `schema/audit-event.schema.json` | JSON Schema de `audit-event/1` |
| `python/audit_fastapi.py` | Middleware FastAPI, emisor, redacción y sink JSONL con hash chain |
| `node/audit-express.js` | Implementación Express del mismo contrato |
| `java/src/main/java/com/stackpractices/audit/AuditCore.java` | Implementación Spring del mismo contrato |
| `python/app.py`, `node/app.js`, `java/.../DemoController.java` | API de pedidos de juguete usada por el harness |
| `scripts/run_harness.py` | Levanta las tres APIs, envía la matriz fija de peticiones y regenera fixtures |
| `scripts/verify_audit_trail.py` | Valida schema, redacción, outcomes, correlación, bytes canónicos y hash chains |
| `scripts/render_evidence_svgs.py` | Regenera los datasets derivados y los gráficos SVG localizados |
| `scripts/query_audit_trail.py` | CLI pequeña para consultas por actor, denegaciones, recurso y correlación |
| `fixtures/` | Eventos JSONL registrados, reportes de verificación y tampering, tamaños medidos, datasets derivados y SVG de evidencia |

## Ejemplos de consulta

```bash
python scripts/query_audit_trail.py fixtures/audit-events.python.jsonl --actor demo-user-42
python scripts/query_audit_trail.py fixtures/audit-events.python.jsonl --denied
python scripts/query_audit_trail.py fixtures/audit-events.python.jsonl --resource order:42
python scripts/query_audit_trail.py fixtures/audit-events.python.jsonl --correlation corr-refund-success-001
```

Como los tres fixtures son byte a byte idénticos, los mismos comandos funcionan contra los fixtures de `node` y `java`.

## Frontera de almacenamiento

`JsonlAuditSink` es un transporte local determinista con una hash chain SHA-256. Sirve para tests, desarrollo local y herramientas pequeñas. No es por sí solo un archivo de cumplimiento: una audit trail de producción todavía necesita un sink separado, escritores restringidos, retención, revisión de accesos y almacenamiento inmutable o con respaldo WORM cuando el modelo de amenaza lo exige. El verificador de `fixtures/tamper-report.txt` muestra lo que la hash chain sí detecta: una mutación de un centavo en el primer evento cambia el hash recalculado de la entrada.

## Reproducir los números de tamaño

`fixtures/volume-bytes.csv` se regenera con el harness. Los eventos canónicos medidos ocupan 506–742 bytes y las entradas JSONL almacenadas con hash chain ocupan 693–929 bytes, terminador de línea incluido en este fixture. Esos números corresponden a este schema y a esta forma de payload, no son una estimación universal de logging.

## Gráficos de evidencia

Ejecuta `python scripts/render_evidence_svgs.py` para regenerar los gráficos derivados de datos que usa la recipe. El script lee el fixture JSONL registrado, el reporte de tampering y las medidas de bytes; escribe `fixtures/hash-chain-evidence.json` y `fixtures/storage-overhead.csv`; después renderiza variantes SVG desktop y móvil en inglés y español. Solo usa la biblioteca estándar de Python, así que los gráficos se reproducen sin navegador ni herramienta de diseño.
