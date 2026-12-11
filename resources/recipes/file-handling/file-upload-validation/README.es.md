# Validación de Subida de Archivos — Laboratorio complementario

Laboratorio medido para [Validación de Subida de Archivos](https://stackpractices.com/es/recipes/file-upload-validation/).

El laboratorio genera un corpus adversarial de 24 archivos y ejecuta la misma política en tres implementaciones sin dependencias de framework: Python, Node.js y Java. En la corrida medida, los tres runtimes tomaron la misma decisión de aceptar o rechazar en todos los fixtures.

## Requisitos

- Python 3.11+; Pillow solo hace falta para regenerar los fixtures JPEG/EXIF
- Node.js 20+
- Java 17+ disponible como `java` y `javac` en `PATH` para la corrida cross-runtime
- No hace falta Redis, antivirus ni servidor web

## Ejecutar

```bash
python tools/build_fixtures.py --out fixtures
python -m upload_lab --fixtures fixtures/manifest.json --runtime all --out evidence/upload-matrix.json
python tools/render_matrix.py --evidence evidence/upload-matrix.json --out assets
python tools/verify_exif.py fixtures/files/exif-gps.jpg evidence/exif-report.json evidence/exif-gps-reencoded.jpg
python tools/render_evidence_panel.py --matrix evidence/upload-matrix.json --exif evidence/exif-report.json --out assets
```

Si Java no está en `PATH`, define primero `JAVA_CMD` con la ruta del ejecutable.

Ejecuta los tests:

```bash
python -m pytest tests/ -q
```

## Qué muestra la corrida medida

El transcript está en [`evidence/upload-lab-output.txt`](evidence/upload-lab-output.txt). En la corrida del 2026-12-11:

- 24/24 fixtures produjeron la misma decisión en Python 3.15.2, Node.js 26.13.1 y Temurin Java 21.0.13.1.
- Solo extensión aceptó 17/19 fixtures inválidos.
- Solo MIME declarado aceptó 17/19 fixtures inválidos.
- Solo magic bytes aceptó 13/19 fixtures inválidos y rechazó el SVG válido porque SVG es un formato textual.
- La pipeline completa aceptó 5/5 fixtures válidos y 0/19 inválidos.

La matriz completa está en [`evidence/upload-matrix.json`](evidence/upload-matrix.json). Los SVG generados están en [`assets/`](assets/). La verificación EXIF está en [`evidence/exif-report.json`](evidence/exif-report.json): el bloque GPS fabricado existe antes de re-codificar y desaparece después.

## Archivos

| Ruta | Propósito |
| --- | --- |
| `tools/build_fixtures.py` | Genera el corpus adversarial y el manifest con hashes SHA-256 |
| `upload_validator_core.py` | Núcleo Python copiable: tamaño, extensión, MIME, magic bytes e inspección previa de archives |
| `upload_lab/validator.py` | Validador de referencia en Python; añade parsing profundo y política de filename alrededor del núcleo |
| `node/upload_validator_core.js` | Núcleo Node.js copiable compartido con el validador medido |
| `node/upload_validator.js` | Implementación Node.js de la misma política |
| `java/UploadValidatorCore.java` | Núcleo Java copiable compartido con el validador medido |
| `java/UploadValidator.java` | Implementación Java de la misma política |
| `upload_lab/__main__.py` | Runner cross-runtime y comparación de pipelines |
| `tools/render_matrix.py` | Genera matrices SVG localizadas desktop/móvil |
| `tools/render_evidence_panel.py` | Genera los paneles visuales de evidencia EXIF e inspección previa de archivos |
| `tools/verify_exif.py` | Re-codifica el fixture EXIF y verifica la eliminación de metadata |
| `fixtures/` | Corpus generado; archivos pequeños, incluida una bomba ZIP acotada |
| `evidence/` | Salida medida usada por el artículo |
| `upload_quota.py` | Ejemplo de cuota con Redis: consumir cuota solo después de validar |
| `nginx-uploads.conf` | Headers seguros para servir subidas |
| `legacy/` | Snippets anteriores conservados como referencia; no son la pipeline medida |

Los validadores evitan dependencias para que el experimento sea reproducible. No sustituyen parsers maduros de producción, escaneo antivirus ni un sanitizador XML dedicado. Sirven para verificar comportamiento por capas y orden de rechazo; después lleva esa misma política al parser y stack real de tu aplicación.
