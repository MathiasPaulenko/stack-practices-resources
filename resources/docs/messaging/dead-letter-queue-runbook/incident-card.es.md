# Ficha de incidente DLQ — <id-de-incidente>

## Alcance

- Cola/topic: `<broker>` / `<cola-o-topic>` / `<entorno>`
- Alerta abierta en: `<AAAA-MM-DD HH:mm UTC>`
- Responsable del incidente: `<nombre>`; suplente: `<nombre>`
- Equipo dueño del consumidor/servicio: `<equipo>`
- Severidad: `<sev1|sev2|sev3>` porque `<impacto de negocio>`
- Timebox de triage: `<minutos>` minutos
- Deploy o cambio de configuración relacionado: `<release-o-ninguno>`

## Contención inmediata

- [ ] Pausar o limitar el redrive automático. No borrar ni hacer replay masivo antes de clasificar.
- [ ] Registrar backlog actual, edad del mensaje más antiguo, lag del consumidor y salud downstream.
- [ ] Inspeccionar una muestra sin mutar el backlog cuando el broker lo permita.
- [ ] Exportar o guardar snapshot del backlog antes de cualquier operación destructiva en RabbitMQ/SQS.

## Clasificación

| Grupo | Cantidad | Categoría de fallo | IDs de mensaje de ejemplo | Disposición propuesta | Evidencia requerida |
| --- | ---: | --- | --- | --- | --- |
| A | `<n>` | `<categoría>` | `<ids>` | `<replay/discard/transform/hold>` | `<prueba>` |
| B | `<n>` | `<categoría>` | `<ids>` | `<replay/discard/transform/hold>` | `<prueba>` |

## Gates de replay

- [ ] Causa raíz corregida o dependencia recuperada: `<evidencia>`
- [ ] Versión/deploy del consumidor que procesará los mensajes reenviados: `<versión>`
- [ ] La idempotencia o deduplicación cubre la ventana de replay: `<evidencia>`
- [ ] Impacto de ordenación aceptado para las keys afectadas: `<sí/no/alcance>`
- [ ] Los mensajes siguen siendo relevantes para el negocio: `<evidencia>`
- [ ] Aprobador del replay: `<nombre>` a las `<hora>`

## Registro de ejecución

| Fase | Tamaño/rate | Inicio | Fin | Resultado | Evidencia |
| --- | --- | --- | --- | --- | --- |
| Canary | `<1-5 mensajes>` | `<hora>` | `<hora>` | `<pass/fail>` | `<enlace/salida>` |
| Batch 1 | `<n @ rate>` | `<hora>` | `<hora>` | `<pass/fail>` | `<enlace/salida>` |
| Batch 2 | `<n @ rate>` | `<hora>` | `<hora>` | `<pass/fail>` | `<enlace/salida>` |

## Condiciones de parada

Detener el replay y volver a triage si ocurre cualquiera de estos casos:

- Las nuevas entradas en DLQ aumentan en lugar de disminuir.
- El error rate, la latencia o la saturación downstream supera `<umbral>`.
- Se observa un side effect duplicado o una violación de ordenación.
- Aparece una clase de mensaje que no estaba en la clasificación aprobada.

## Cierre

- Backlog accionable final: `<n>`; ids/categorías restantes: `<ids>`
- Mensajes descartados archivados en: `<ubicación-o-ninguna>`
- Responsable y fecha límite de revisión de mensajes retenidos: `<responsable>`, `<hora>`
- Estado downstream verificado mediante: `<comprobación>`
- Registro de decisión: `<enlace>`
- Cerrado por/en: `<nombre>`, `<AAAA-MM-DD HH:mm UTC>`
