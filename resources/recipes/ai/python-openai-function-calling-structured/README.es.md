# Extracción estructurada con OpenAI en Python

Código ejecutable de acompañamiento para la receta de StackPractices
[Salidas estructuradas de OpenAI en Python](https://stackpractices.com/es/recipes/python-openai-function-calling-structured/).

El proyecto usa la Responses API y `responses.parse` para convertir texto libre en un modelo tipado de Pydantic. La sonda offline usa la serialización real del SDK de OpenAI con un transporte simulado, así puedes inspeccionar el JSON Schema strict exacto y ejercitar las ramas de fallo sin API key ni llamadas de red.

## Contenido

- `structured_extract.py` — helper de producción con un `ProductReview` tipado, restricciones de schema strict, manejo de rechazos e incompletos, reintento acotado para salida truncada y excepciones de dominio.
- `examples/extract_review.py` — ejemplo mínimo ejecutable usado verbatim en la receta.
- `examples/offline_probe.py` — sonda offline determinista del schema enviado y de las ramas de fallo.
- `examples/legacy_chat_parse.py` — ruta de parseo segura para integraciones existentes con Chat Completions.
- `tests/` — suite de pytest basada en `httpx2.MockTransport`; no necesita credenciales de OpenAI.
- `results/offline-probe.txt` — transcripción estable producida por la sonda.
- `results/strict-request.json` — payload exacto capturado de la serialización real del SDK.
- `spec/live-measurements.md` — diseño exacto pendiente para mediciones en vivo; no es evidencia.
- `main.py` — punto de entrada compatible con versiones anteriores del ejemplo.

## Instalación

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

## Ejecutar las comprobaciones offline

No hace falta API key:

```bash
python -m pytest -q
python -m examples.offline_probe
```

La sonda reescribe `results/strict-request.json` de forma determinista. Su salida estándar debe coincidir exactamente con `results/offline-probe.txt`.

## Ejecutar contra la API de OpenAI

Define primero `OPENAI_API_KEY` en el entorno. Las llamadas a la API consumen créditos.

```bash
python main.py
```

El modelo por defecto en `structured_extract.py` es `gpt-6.3-astra`, siguiendo la documentación actual de Responses API. Pinéalo o sobrescríbelo en tu despliegue en vez de tratarlo como configuración invisible.

## Estado de la evidencia en vivo

Este repositorio no incluye mediciones contra la API real porque el entorno de trabajo no tenía `OPENAI_API_KEY` disponible. `spec/live-measurements.md` define la corrida exacta que queda pendiente. No copies cifras de latencia, coste o precisión desde aquí sin regenerarlas con tu propia clave y registrar modelo, versión del SDK, fecha y respuestas crudas.
