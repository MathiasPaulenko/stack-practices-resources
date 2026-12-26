# Registro de decisión DLQ — <id-de-incidente>

## Contexto

- Broker/objeto: `<broker>` / `<cola-o-topic>`
- Backlog durante triage: `<n>` mensajes; más antiguo: `<edad>`
- Versión del consumidor en el fallo: `<versión>`
- Versión del consumidor en el replay: `<versión>`
- Export/snapshot: `<ruta-o-enlace>`

## Grupos de mensajes

| Grupo | IDs de mensaje | Categoría | Disposición | Por qué es seguro | Evidencia |
| --- | --- | --- | --- | --- | --- |
| A | `<ids>` | `<categoría>` | `<replay>` | `<fix, idempotencia, frescura, ordenación>` | `<enlaces/salidas>` |
| B | `<ids>` | `<categoría>` | `<discard>` | `<por qué recuperarlo es imposible o dañino>` | `<enlaces/salidas>` |
| C | `<ids>` | `<categoría>` | `<hold>` | `<qué se desconoce>` | `<responsable/fecha límite>` |

## Autorización del replay

- Aprobado por: `<nombre/rol>`
- Hora de aprobación: `<AAAA-MM-DD HH:mm UTC>`
- Tamaño máximo de batch: `<n>`
- Rate máximo: `<mensajes/segundo>`
- Canary obligatorio: `<sí/no>`
- Condiciones de parada copiadas de la ficha de incidente: `<sí/no>`

## Resultado

- Resultado del canary: `<pass/fail>`; evidencia: `<salida>`
- Resultado del replay por batches: `<pass/fail>`; evidencia: `<salida>`
- Mensajes reenviados: `<n>`
- Mensajes descartados: `<n>`; archivo: `<ubicación>`
- Mensajes retenidos: `<n>`; responsable: `<nombre>`; fecha límite de revisión: `<hora>`
- Verificación final: `<depth/lag/comprobación downstream>`

## Seguimiento

- Responsable de la causa raíz: `<equipo>`
- Acción preventiva: `<acción>`
- Mejora de detección: `<alerta/query/dashboard>`
- Revisión completada en: `<AAAA-MM-DD HH:mm UTC>`
