# Plantilla de Historia de Usuario — Recursos Companion

Artefactos descargables para la [Plantilla de Historia de Usuario](https://stackpractices.com/es/docs/user-story-template/) en StackPractices.

La unidad útil no son solo las tres líneas de la historia. Es el bucle de preparación: escribir un corte fino → declarar confirmación observable → acotar el alcance → validar el resultado → compararlo con lo que los backlogs públicos suelen omitir.

## Archivos

### Plantilla, ejemplo y variantes

| Archivo | Qué es |
|---------|--------|
| `user-story-template.es.md` | Plantilla Markdown copiable en español: historia canónica, criterios de aceptación, restricciones, fuera de alcance, preguntas abiertas y checklist de preparación. |
| `user-story-template.md` | Versión inglesa de la misma plantilla. El linter entiende el formato y los encabezados en español. |
| `examples/filled-example-order-alerts.es.md` | Ejemplo completo en español. Mantiene las decisiones de implementación fuera del enunciado en vez de convertir la tarjeta en una mini-spec. |
| `filled-example-push-notifications.md` | Versión inglesa del mismo ejemplo. |
| `examples/bad-story-mini-spec.md` | Fixture roto: rol genérico, trabajo de implementación dentro de la historia, criterios vagos y ausencia de límite de alcance. |
| `variants/bug-story-template.md` / `.es.md` | Variante para bugs que conserva comportamiento esperado, observado, frecuencia y límite de regresión. |
| `variants/enabler-story-template.md` / `.es.md` | Variante enabler o de deuda técnica centrada en el consumidor de la capacidad y en un resultado operativo medible. |
| `variants/spike-story-template.md` / `.es.md` | Variante de investigación con pregunta de decisión, timebox, requisitos de evidencia y siguiente acción explícita. |
| `trackers/github-user-story-form.yml` | Formulario de issue para GitHub. Copiar a `.github/ISSUE_TEMPLATE/user-story.yml`. |
| `trackers/jira-user-story-template.md` | Versión en markup estilo Jira para descripciones de issues. |
| `case-studies.md` / `case-studies.es.md` | Cuatro historias públicas reales de GitHub reparadas como tarjetas más finas y testeables, con enlaces a las fuentes. |

### Linter y fixtures

| Archivo | Qué es |
|---------|--------|
| `story_lint.py` | Heurística Python sin dependencias que puntúa una historia Markdown completa de 0 a 10. Los placeholders sin resolver bloquean incluso con puntuación numérica alta. |
| `lint-output.good.txt` | Salida capturada del fixture inglés correcto. |
| `lint-output.good.es.txt` | Salida capturada del fixture español correcto. |
| `lint-output.bad.txt` | Salida capturada del fixture tipo mini-spec. |
| `lint-output.blank-template.txt` | Salida que muestra que la plantilla inglesa en blanco falla hasta reemplazar placeholders. |
| `lint-output.blank-template.es.txt` | Mismo bloqueo para la plantilla española en blanco. |
| `tests/` | Suite `unittest` de stdlib que cubre extracción, fixtures, muestreo, consistencia del dataset y SVG generados. |

### Dataset público y evidencia

| Archivo | Qué es |
|---------|--------|
| `collect_user_story_dataset.py` | Colector reproducible del dataset público de GitHub. Requiere `gh auth login`. Escanea repositorios y ventanas de creación fijas, selecciona coincidencias uniformemente espaciadas y guarda metadatos más clasificaciones booleanas, no cuerpos completos. |
| `dataset/public-user-stories.csv` | Dataset por filas: 40 historias públicas, 10 por repositorio. |
| `dataset/summary.json` | Tasas agregadas de campos y ausencias, conteos de escaneo, ventanas y fecha de extracción. |
| `dataset/README.md` | Método de muestreo y caveats. Léelo antes de citar porcentajes. |
| `generate_evidence_svgs.py` | Genera los SVG de tasas de ausencia del corpus y de puntuaciones de preparación usados en el artículo a partir del CSV y el resumen. |
| `out/user-story-corpus-failures*.svg` | Gráficos en inglés/español, escritorio/móvil, para tasas de ausencia. |
| `out/user-story-readiness-scores*.svg` | Gráficos en inglés/español, escritorio/móvil, con la puntuación estructural de cada issue muestreada, medias por repositorio y el umbral de 8/10. |

## Inicio rápido

### 1. Rellena la plantilla

```bash
cp user-story-template.es.md HISTORIA-123-avisos-pedido.md
```

Reemplaza cada placeholder entre corchetes. Si una restricción no aplica, escribe `Ninguna fuera de los estándares del equipo` en vez de dejar la sección vacía.

### 2. Valida antes del refinement

```bash
python story_lint.py --lang es HISTORIA-123-avisos-pedido.md
```

El umbral de aprobación es 8/10, pero los placeholders bloquean con cualquier puntuación. Prueba los fixtures:

```bash
python story_lint.py filled-example-push-notifications.md
python story_lint.py examples/bad-story-mini-spec.md
python story_lint.py --lang es user-story-template.es.md
```

Resultados esperados: pasa, falla, falla. La plantilla en blanco falla a propósito.

### 3. Instala la versión para tracker

GitHub:

```bash
mkdir -p .github/ISSUE_TEMPLATE
cp trackers/github-user-story-form.yml .github/ISSUE_TEMPLATE/user-story.yml
```

El formulario exige historia, criterios de aceptación, campo de fuera de alcance y confirmaciones de preparación. La etiqueta `user-story` se aplica solo si existe en el repositorio.

Jira:

Copia `trackers/jira-user-story-template.md` en la plantilla de descripción o en la automatización que crea historias. Jira no fuerza campos Markdown individuales, así que usa el linter o una convención de revisión para controlar calidad.

### 4. Ejecuta tests

```bash
python -m unittest discover -s tests -v
```

### 5. Regenera dataset y gráficos

```bash
gh auth login
python collect_user_story_dataset.py --sample-per-repo 10 --output-dir dataset
python generate_evidence_svgs.py --dataset dataset/public-user-stories.csv --summary dataset/summary.json --output-dir out
```

## Relacionados

- Doc: https://stackpractices.com/docs/user-story-template/
- Doc (ES): https://stackpractices.com/es/docs/user-story-template/
