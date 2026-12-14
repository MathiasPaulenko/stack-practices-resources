# Plantilla de revisión operativa semanal — Recursos companion

Archivos descargables para la [Weekly Ops Review Template](https://stackpractices.com/es/docs/weekly-ops-review-template/) de StackPractices.

## Archivos

| Archivo | Qué es |
|---------|--------|
| `weekly-ops-review.md` | Minuta en blanco en inglés. Cópiala en tu repo o wiki y rellénala antes de la revisión semanal. |
| `weekly-ops-review.es.md` | Versión en español de la minuta en blanco. |
| `week.example.json` | Exportación semanal sintética pero internamente consistente usada por el ejemplo trabajado. Incluye incidentes, paging, cambios de monitorización, salud de servicios, costes, una medida de eficiencia, riesgos y acciones. |
| `summarize-week.py` | Script Python solo con stdlib que convierte el JSON en la tabla “Week at a glance” y sus warnings. |
| `summary.expected.md` | Salida exacta de `summarize-week.py week.example.json` para el fixture versionado. |
| `render-weekly-ops-example.py` | Genera la minuta Markdown rellenada desde `week.example.json`. |
| `weekly-ops-review.example.md` | Ejemplo trabajado generado para la semana del 2026-07-06 al 2026-07-12. Nombres y servicios son ficticios; los cálculos y la validación son reales. |
| `weekly-ops-review.bad.md` | Minuta incompleta a propósito para verificar los fallos del validador. |
| `validate-weekly-ops-review.py` | Validador solo con stdlib para las minutas EN/ES que rechaza secciones ausentes, placeholders, responsables vagos, fechas no ISO y acciones sin condición de cierre. |
| `render-evidence-assets.py` | Genera los assets SVG deterministas de evidencia desde el fixture y el CSV de cobertura. |
| `evidence/*.svg` | Evidencia visual localizada en desktop/tablet/móvil: paneles de decisión del fixture y matriz de cobertura de revisiones canónicas. |
| `verify-companion.py` | Reejecuta la cadena reproducible completa: salida del resumen, render del ejemplo, regeneración de evidencia SVG, validación correcta y fallos esperados. |
| `coverage-matrix.csv` / `.md` | Comparación legible por máquina de campos de revisión entre Google SRE, PagerDuty, Cortex, Stoa y esta plantilla. Revisada el 2026-12-14. |

## Uso

1. Copia `weekly-ops-review.md` o `weekly-ops-review.es.md` en tu repositorio o wiki.
2. Exporta los datos de la semana a un JSON con la forma de `week.example.json`. El fixture es un contrato de entrada, no una integración: adapta la exportación a PagerDuty/Opsgenie, tu gestor de incidentes, tu dashboard de SLO y tu exportación de facturación cloud.
3. Genera la tabla ejecutiva:

```bash
python summarize-week.py week.example.json
```

La salida esperada está versionada como `summary.expected.md`. El fixture actual avisa de un aumento de coste cloud del 5,5%, un error budget reducido al 42% y un 44% de alertas con paging no accionables.

4. Renderiza el ejemplo rellenado:

```bash
python render-weekly-ops-example.py week.example.json weekly-ops-review.example.md
```

5. Valida una minuta rellenada antes de cerrar la reunión:

```bash
python validate-weekly-ops-review.py weekly-ops-review.example.md
```

Resultado esperado:

```text
PASS weekly-ops-review.example.md
required sections present: 10/10
new action items valid: 4/4
```

La plantilla en blanco y `weekly-ops-review.bad.md` fallan la validación intencionadamente. Regenera la evidencia visual con:

```bash
python render-evidence-assets.py
```

Ejecuta toda la cadena con:

```bash
python verify-companion.py
```

## Fuentes usadas en la matriz de cobertura

- Google SRE, [Communications: Production Meetings](https://sre.google/sre-book/communication-and-collaboration/)
- Google SRE, [Example Production Meeting Minutes](https://sre.google/sre-book/production-meeting/)
- PagerDuty, [On-Call Review](https://docs.pagerduty.com/ops-guides/operational-reviews-guide/on-call-review)
- Cortex, [Running an OpEx Review](https://docs.cortex.io/solutions/drive-framework/running-an-opex-review)
- Stoa, [SRE Reliability Review](https://withstoa.com/templates/sre-reliability-review)

El CSV marca `partial` cuando una fuente trata una señal pero no la convierte en un campo permanente del artefacto semanal.
