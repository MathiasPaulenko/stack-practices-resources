# Especificación Técnica: <Nombre de la feature o el cambio>

| Campo | Valor |
|---|---|
| Estado | borrador |
| Versión | 0.1 |
| Responsable | <nombre del responsable> |
| Revisores | <nombres de revisores> |
| Fecha de aprobación | <AAAA-MM-DD cuando se apruebe> |
| Fuente de requisitos | <ticket, PRD o enlace y versión de la feature spec> |

Usa este archivo como documento de decisión, no como reporte de estado. Conserva las secciones, reemplaza cada placeholder y elimina la guía que no aplique solo después de explicitar la decisión.

## 1. Contexto y Alcance

- Problema: <qué está roto, falta o cuesta demasiado hoy>
- Usuarios o sistemas afectados: <quién nota el cambio>
- Dentro de alcance: <sistemas, flujos y restricciones que cubre esta spec>
- Fuera de alcance: <trabajo adyacente que los revisores podrían asumir por error>
- Fuente y versión de requisitos: <de dónde salieron los requisitos>

## 2. Objetivos y No Objetivos

### Objetivos

- <resultado observable 1>
- <resultado observable 2>

### No Objetivos

- <cosa que deliberadamente no vas a resolver>
- <restricción o problema adyacente que los revisores no deberían expandir>

## 3. Requisitos

### Requisitos funcionales

| ID | Requisito | Fuente |
|---|---|---|
| FR-1 | <comportamiento observable que el sistema debe proporcionar> | <fuente> |
| FR-2 | <comportamiento observable que el sistema debe proporcionar> | <fuente> |

### Requisitos no funcionales

| ID | Requisito | Objetivo | Verificación |
|---|---|---|---|
| NFR-1 | <requisito de latencia, disponibilidad, costo, seguridad u operabilidad> | <umbral numérico con unidad> | <prueba, métrica o revisión que lo demuestra> |

## 4. Diseño Propuesto

### Resumen

<Describe el diseño elegido en unos pocos párrafos. Escribe para el revisor que necesita desafiarlo, no para la persona que ya estuvo en las reuniones.>

### Datos y contratos

<Incluye solo los detalles de esquema, API, eventos o contratos que afectan una decisión. Enlaza contratos o diagramas completos cuando ya existan.>

### Modos de fallo

| Fallo | Detección | Comportamiento |
|---|---|---|
| <qué se rompe> | <cómo lo detecta el sistema> | <qué experimentan callers o usuarios> |

## 5. Registro de Decisiones

Registra las opciones que cambiaron el diseño. No enumeres alternativas imaginarias; escribe las que alguien defendió de verdad.

| ID | Opción | Trade-off | Decisión |
|---|---|---|---|
| ALT-1 | <alternativa> | <qué mejora y qué cuesta; rechazada porque ...> | Rechazada |
| ALT-2 | <opción elegida> | <por qué este trade-off es aceptable> | Aceptada |

## 6. Preocupaciones Transversales

Responde cada preocupación o escribe por qué no aplica. No dejes el área en blanco porque resulte incómoda.

- Seguridad y privacidad: <amenazas, exposición de datos, impacto en authz/authn>
- Observabilidad: <métricas, logs, trazas, alertas y ownership>
- Rendimiento y escalabilidad: <supuestos de carga, cuellos de botella y límites>
- Costo: <cambios de infraestructura, vendor u operación>

## 7. Rollout, Migración y Rollback

### Rollout

<Etapas, flags, cohortes, aprobaciones y criterios de parada.>

### Migración

<Backfills, ventanas de compatibilidad, migración de clientes o conversión de estado. Escribe “Sin migración” solo cuando sea verdad.>

### Rollback

Disparador de rollback: <condición medible que detiene el rollout>.

Acción de rollback: <acción exacta que restaura el comportamiento anterior, qué pasa con el estado nuevo y quién puede ejecutarla>.

## 8. Pruebas y Aceptación

Cada ID de requisito de la sección 3 debe aparecer aquí. Si un requisito no se puede verificar, todavía no está listo.

| Requisito | Prueba o verificación de aceptación |
|---|---|
| FR-1 | <prueba, inspección o evidencia de aceptación> |
| FR-2 | <prueba, inspección o evidencia de aceptación> |
| NFR-1 | <medición y verificación del umbral> |

## 9. Riesgos y Preguntas Abiertas

### Riesgos

| Riesgo | Impacto | Mitigación | Responsable |
|---|---|---|---|
| <fallo o riesgo de adopción específico> | <qué pasa si ocurre> | <qué reduce probabilidad o blast radius> | <responsable> |

### Preguntas Abiertas

Escribe “Ninguna” solo cuando la revisión realmente no tenga decisiones abiertas. Si hay preguntas, cada una necesita responsable y fecha.

| ID | Pregunta | Responsable | Fecha límite |
|---|---|---|---|
| OQ-1 | <pregunta que todavía afecta el diseño> | <responsable> | <AAAA-MM-DD> |

## 10. Registro de Cambios

Agrega una fila cada vez que la spec cambie después de empezar la revisión. Si la implementación se desvía sin una fila, el documento quedó desactualizado.

| Versión | Fecha | Cambio | Autor |
|---|---|---|---|
| 0.1 | <AAAA-MM-DD> | Borrador inicial. | <autor> |
