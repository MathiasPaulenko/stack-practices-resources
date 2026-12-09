# Plantilla de Reporte de Bug — Recursos complementarios

Artefactos descargables de la [Plantilla de Reporte de Bug](https://stackpractices.com/es/docs/bug-report-template/) en StackPractices.

La pieza útil no es solo la plantilla Markdown. Es el bucle: escribir el reporte → comprobar que está completo antes de enviarlo → instalar la misma estructura en el tracker → compararlo con lo que contienen los reportes públicos reales.

## Archivos

### Plantilla e instalación en trackers

| Archivo | Qué es |
|---------|--------|
| `bug-report-template.md` | Reporte de bug en Markdown listo para copiar, con reproducción, esperado vs actual, entorno, límite de regresión, frecuencia, impacto/workaround, evidencia y verificación de redacción. |
| `bug-report-template.es.md` | Versión en español del mismo reporte Markdown. El linter acepta encabezados en inglés y en español. |
| `github-issue-form.yml` | Formulario de issue de GitHub que exige resumen, reproducción, comportamiento esperado/actual, versión, entorno, frecuencia y confirmación de redacción. Copiar en `.github/ISSUE_TEMPLATE/bug-report.yml`. |
| `gitlab-issue-template.md` | Plantilla de descripción para issues de GitLab. Copiar en `.gitlab/issue_templates/Bug.md`. El quick action `/label` es un ejemplo y solo se ejecuta si quien reporta tiene permiso. |
| `evidence/bug-report-github-form-validation-desktop.png` | Captura recortada del formulario de GitHub instalado tras un intento real de envío vacío. Los campos obligatorios muestran `Field can not be empty`. |
| `evidence/bug-report-github-form-validation-mobile.png` | Captura del mismo estado de validación en viewport estrecho, usada como imagen móvil del artículo. |
| `evidence/bug-report-github-form-frequency-default.png` | Detalle que muestra que el dropdown obligatorio `Frequency` aparece con `Always` ya seleccionado. |

### Linter y fixtures

| Archivo | Qué es |
|---------|--------|
| `lint-bug-report.py` | Script Python sin dependencias que puntúa un reporte Markdown completado de 0 a 10. Falla los placeholders sin reemplazar aunque el score sea alto y avisa sobre posibles tokens, cookies, credenciales y claves privadas. |
| `examples/good-report.md` | Fixture completo en inglés que pasa el linter. |
| `examples/good-report.es.md` | Fixture completo en español que pasa el linter. |
| `examples/bad-report.md` | Fixture roto con campos vagos, placeholders y material ficticio con forma de credencial. |
| `lint-output.good.txt` | Salida real del fixture inglés que pasa. |
| `lint-output.good.es.txt` | Salida real del fixture español que pasa. |
| `lint-output.bad.txt` | Salida real del fixture roto. |
| `lint-output.blank-template.txt` | Salida real que demuestra que la plantilla inglesa en blanco falla hasta reemplazar los placeholders. |
| `lint-output.blank-template.es.txt` | Salida real que demuestra el mismo bloqueo para la plantilla española en blanco. |

### Dataset de reportes públicos

| Archivo | Qué es |
|---------|--------|
| `collect_bug_report_dataset.py` | Colector del dataset de issues públicos de GitHub. Requiere `gh auth login`. Guarda metadatos y clasificaciones booleanas, no cuerpos completos. |
| `dataset/public-bug-reports.csv` | Dataset por fila: 72 reportes públicos creados entre 2025-01-01 y 2026-09-30, extraídos el 2026-12-09. |
| `dataset/summary.json` | Tasas agregadas por campo y metadatos de cohortes generados por el colector. |
| `dataset/README.md` | Método de muestreo y caveats. Léelo antes de citar porcentajes. |
| `generate_evidence_svgs.py` | Genera los SVG de cobertura de campos, tiempos de respuesta y terminal del linter usados en el artículo, a partir del CSV y de la salida real. |

## Inicio rápido

### 1. Completa el reporte Markdown

```bash
cp bug-report-template.md BUG-1234-checkout-payment-sheet.md
```

Reemplaza todos los placeholders entre corchetes. Si un dato se desconoce, escribe `unknown`; un desconocido explícito es más útil que un campo vacío.

### 2. Revisa el reporte antes de enviarlo

```bash
python lint-bug-report.py BUG-1234-checkout-payment-sheet.md
```

El umbral por defecto es 8/10. Los placeholders bloquean el pase incluso por encima del umbral, porque una plantilla que todavía contiene `[exact input]` no está completada.

Prueba los fixtures:

```bash
python lint-bug-report.py examples/good-report.md
python lint-bug-report.py examples/bad-report.md
python lint-bug-report.py bug-report-template.md
```

Resultados esperados: pasa, falla, falla. La plantilla en blanco falla a propósito.

### 3. Instala la versión para el tracker

GitHub:

```bash
mkdir -p .github/ISSUE_TEMPLATE
cp github-issue-form.yml .github/ISSUE_TEMPLATE/bug-report.yml
```

GitHub renderiza el YAML como formulario y bloquea el envío cuando falta un campo de texto obligatorio. Los dropdowns dan un enforcement más débil: `Frequency` aparece con `Always` preseleccionado. La etiqueta `bug` solo se aplica si existe en el repositorio.

GitLab:

```bash
mkdir -p .gitlab/issue_templates
cp gitlab-issue-template.md .gitlab/issue_templates/Bug.md
```

GitLab copia la plantilla en la descripción cuando se selecciona. No exige campos individuales, así que la calidad depende del linter o de la convención de revisión.

### 4. Regenera el dataset de reportes públicos

```bash
gh auth login
python collect_bug_report_dataset.py --sample-per-repo 10 --needs-info-per-repo 6 --output-dir dataset
```

Después reconstruye los gráficos de evidencia del artículo:

```bash
python generate_evidence_svgs.py --dataset dataset/public-bug-reports.csv --output-dir out
```

## Relacionados

- Documento: https://stackpractices.com/docs/bug-report-template/
- Documento (ES): https://stackpractices.com/es/docs/bug-report-template/
