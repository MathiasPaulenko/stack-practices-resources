# Plantilla de especificación técnica — Complemento

Archivos complementarios para la [plantilla de spec técnica](https://stackpractices.com/es/docs/technical-spec-template/) en StackPractices.

## Archivos

| Archivo | Qué es |
|---------|--------|
| `technical-spec-template.md` | Plantilla en blanco en inglés, lista para copiar en `docs/specs/` |
| `technical-spec-template.es.md` | Plantilla en blanco en español con el mismo contrato e IDs de requisitos |
| `example-filled-spec.md` | Ejemplo completo en inglés: migración de validación a Orders Service v2 |
| `example-filled-spec.es.md` | El mismo ejemplo rellenado en español |
| `broken-spec.fixture.md` | Fixture roto a propósito para demostrar qué detecta el validador |
| `validate_spec.py` | Validador Python sin dependencias para el contrato de la spec |
| `corpus/corpus.csv` | Codificación manual de 11 design docs, enhancement proposals y RFCs públicos |
| `corpus/methodology.md` | Criterios de selección, regla de codificación, URLs fijadas y límites de alcance |
| `scripts/build_corpus_charts.py` | Generador sin dependencias de los SVG localizados del corpus |
| `scripts/spec-validation-terminal.tape` | Cinta VHS que regenera el video de evidencia en terminal |
| `results/` | Salida del validador, gráficos generados y captura terminal de la corrida documentada |
| `tests/` | Suite pytest del validador y de la generación de gráficos |

## Validar una spec

Requiere Python 3.10+; no hay dependencias runtime de terceros.

```bash
python validate_spec.py example-filled-spec.md
python validate_spec.py example-filled-spec.es.md
python validate_spec.py broken-spec.fixture.md
python validate_spec.py ruta/a/tu-spec.md --json
```

Resultados esperados en este repo:

- `example-filled-spec.md` sale con código `0` y cero errores.
- `example-filled-spec.es.md` sale con código `0` y cero errores.
- `broken-spec.fixture.md` sale con código `1`; la salida registrada está en `results/validation-broken.txt`.

El validador es más estrecho que un linter general de markdown a propósito. Comprueba el contrato que hace revisable esta plantilla: secciones requeridas, placeholders, metadatos de estado válidos, IDs de requisitos únicos, NFR medibles, verificaciones de aceptación trazadas, alternativas reales, disparador/acción de rollback, preguntas abiertas con responsable y un registro de cambios fechado para specs aprobadas.

## Ejecutar las comprobaciones

```bash
python -m pytest tests -q
python scripts/build_corpus_charts.py
```

La suite de tests y el generador de gráficos se ejecutaron el 2026-12-13. Los SVG quedan en `results/charts/` y se copian al directorio `public/assets/images/` del sitio.

Para regenerar la evidencia de terminal, instala VHS y ffmpeg y ejecuta estos comandos desde este directorio:

```bash
vhs scripts/spec-validation-terminal.tape
ffmpeg -y -sseof -0.1 -i results/captures/spec-validation-terminal.mp4 -frames:v 1 -update 1 results/captures/spec-validation-terminal-poster.webp
```

La captura es evidencia reproducible, no una maqueta: ejecuta el validador sobre los dos ejemplos rellenados y sobre el fixture roto a propósito. VHS y ffmpeg solo son dependencias de documentación; el validador sigue sin dependencias runtime.

## Límite del corpus

El corpus es una muestra orientativa de 11 documentos públicos de CockroachDB, Kubernetes, OpenShift y Rust. Las secciones vacías o `N/A` cuentan como ausentes. Los porcentajes son porcentajes de esos 11 documentos, no estimaciones de toda la industria.
