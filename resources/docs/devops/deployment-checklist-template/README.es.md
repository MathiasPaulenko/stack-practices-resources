# Plantilla de Checklist de Despliegue — Recursos complementarios

Archivos descargables de la [Plantilla de Checklist de Despliegue](https://stackpractices.com/es/docs/deployment-checklist-template/) en StackPractices.

## Archivos

| Archivo | Qué es |
|---------|--------|
| `deployment-checklist-template.md` / `.es.md` | Expediente de release de despliegue centrado en evidencia. Cópialo en tu repo o wiki y rellénalo una vez por release. |
| `example-filled.md` / `.es.md` | El mismo expediente rellenado para `api-billing v2.4.0`, con duración de migración, métricas baseline, trigger de rollback y sign-off. Las URLs usan `.invalid` porque es un ejemplo trabajado. |
| `release-record.yaml` | Registro machine-readable en blanco con placeholders y pistas del validador. El validador lo rechaza hasta que se reemplazan los placeholders. |
| `release-record.good.yaml` | Versión machine-readable del ejemplo rellenado. Pasa el validador. |
| `release-record.bad.yaml` | Registro incompleto usado para probar la salida de error. Es inválido a propósito. |
| `release-record.schema.json` | JSON Schema que describe el expediente machine-readable. |
| `validate-release-record.py` | Validador pequeño que falla cuando falta evidencia crítica del release. Requiere Python y PyYAML. |
| `incidents.yaml` | Incidentes públicos de despliegue mapeados a los controles de la checklist que los exponen. La entrada de Knight Capital incluye datos de cronología de la SEC usados en el visual de incidentes. |
| `canary-deploy.sh` | Ejemplo legacy opcional para Kubernetes + Istio. Conservarlo solo si encaja con tu plataforma; no es el artefacto principal. |
| `deployment-communication.txt` | Nota mínima de handoff. Para comunicación completa con stakeholders, usa la plantilla especializada de comunicación de rollout. |

## Uso

1. Copia `deployment-checklist-template.es.md` en tu repo o wiki.
2. Rellena identidad del release, nivel de riesgo, responsables, métricas, trigger de rollback y enlaces de evidencia antes del despliegue.
3. Copia `release-record.yaml` y rellénalo con los mismos datos; usa `release-record.good.yaml` como referencia completa.
4. Ejecuta el validador contra la copia rellena antes de cerrar el release:

```bash
python validate-release-record.py release-record.yaml
```

Resultado esperado:

```text
PASS release-record.yaml
required evidence present: 18/18
```

El validador también imprime `migration evidence present: 3/3` cuando `migration.applies` es true. Una ejecución fallida imprime la evidencia que falta línea a línea. Prueba con `release-record.bad.yaml` si quieres ver el contrato de error.
