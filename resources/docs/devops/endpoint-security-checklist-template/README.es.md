# Plantilla de Checklist de Seguridad para Endpoints — Companion

Artefactos ejecutables para la
[checklist de seguridad endpoint](https://stackpractices.com/es/docs/endpoint-security-checklist-template/)
de StackPractices: consultas de cumplimiento osquery validadas contra esquemas
pineados, el validador que detecta los errores que traían las copias antiguas,
el dataset de la matriz de verificación por plataforma y los scripts de
gestores de flota.

El punto de este repositorio: la mayoría de checklists de endpoints traen
consultas osquery que fallan en el momento en que las ejecutas. Las versiones
legacy se conservan aquí como fixture (`queries/legacy-queries-2026.sql`) junto
con la prueba de cómo fallan, y el conjunto corregido viene con la prueba de
que funciona.

## Estructura

```
checklist.md                      — la checklist independiente lista para copiar
queries/
  endpoint-compliance.sql         — consultas corregidas, etiquetadas por plataforma, validadas
  legacy-queries-2026.sql         — los originales rotos, conservados como fixture del validador
validate_queries.py               — validador de esquema (python stdlib, sin dependencias)
build_platform_matrix.py          — genera la matriz de verificación desde los specs
run_osquery_file.py               — ejecuta un archivo de consultas en osqueryi, transcripciones
run-evidence.sh                   — regenera toda la evidencia en una sola sesión
linux-lab/Dockerfile              — imagen pineada ubuntu:24.04 + osquery 5.24.1
linux-lab/run-linux-lab.sh        — ejecuta ambos archivos de consultas en un kernel linux real
osquery-endpoint-matrix.json      — dataset generado: qué controles se verifican dónde
specs/osquery-5.24.1/             — especificaciones de tablas osquery 5.24.1 pineadas
intune-compliance.ps1             — extracción de cumplimiento Intune/Graph (sintaxis comprobada)
jamf-filevault-inventory.sh       — inventario FileVault con Jamf Pro API v4
ssh-passphrase-audit.sh           — encuentra claves privadas SSH sin passphrase
evidence/                         — transcripciones de capturas reales + metodología (ver evidence/README.md)
```

## Inicio rápido

```bash
# 1. Valida las consultas corregidas contra los specs osquery pineados
python validate_queries.py queries/endpoint-compliance.sql
# PASS: all statements valid against pinned specs

# 2. Mira al validador detectar las copias legacy (8 errores)
python validate_queries.py queries/legacy-queries-2026.sql --claim-platforms=windows,macos,linux

# 3. Ejecuta las consultas en este host — descarga antes osquery 5.24.1
#    (https://github.com/osquery/osquery/releases/tag/5.24.1)
python run_osquery_file.py queries/endpoint-compliance.sql --osqueryi=/path/to/osqueryi

# 4. Regenera todas las transcripciones de evidencia en una sesión
bash run-evidence.sh /path/to/osqueryi

# 5. Ejecuta ambos archivos de consultas en un kernel linux real (requiere docker)
bash linux-lab/run-linux-lab.sh

# 6. Regraba el vídeo de terminal — necesita bash, python, osqueryi en PATH y vhs
vhs evidence/endpoint-verification.tape
```

## Estado de verificación, con honestidad

| Artefacto | Estado |
| --- | --- |
| Consultas osquery | Ejecutadas en osqueryi 5.24.1 / Windows 11 (transcripciones en `evidence/`); las consultas posix también ejecutadas en un kernel linux real mediante el contenedor pineado (`linux-lab/`, transcripción en `evidence/linux-container-run.txt`); la tabla solo-macOS (`alf`) está validada contra esquema pero no ejecutada — no hay host macOS en el lab |
| ssh-passphrase-audit.sh | Ejecutado contra claves fixture — marca exactamente la desprotegida |
| intune-compliance.ps1 | Parser de PowerShell limpio; validado contra la referencia managedDevice de Graph v1.0; no ejecutado contra un tenant real |
| jamf-filevault-inventory.sh | Validado contra la definición OpenAPI de Jamf Pro API v4 (extracto pineado en `evidence/`); no ejecutado contra un servidor real |

Consulta `evidence/README.md` para la metodología de captura y el entorno.
