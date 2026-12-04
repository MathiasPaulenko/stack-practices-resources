# PRR: notification-service — microservicio Go, Tier 1

> Fecha de revisión: 2026-07-11 · Objetivo de release: 2026-07-20

## Hallazgos de la Revisión

| Dominio | Hallazgo | Riesgo | ¿Bloquea? | Mitigación | Owner | Fecha |
|---------|----------|--------|-----------|------------|-------|-------|
| Observabilidad | Sin dashboard de conexiones WebSocket | Medium | No | Dashboard en el sprint de lanzamiento | alice | 07-15 |
| Alerting | Conexiones rechazadas sin alerta | High | Sí | Alerta cableada y probada | bob | 07-14 |
| Seguridad | Validación JWT sin test de expiración | High | Sí | Test añadido a CI | carol | 07-14 |
| Documentación | Sin runbook de rollback | Medium | No | Runbook + walkthrough | alice | 07-16 |
| Operacional | On-call sin formación en WebSocket | Medium | No | Sesión de formación | platform | 07-18 |

## Sign-Off

| Rol | Nombre | Decisión |
|-----|--------|----------|
| Owner de ingeniería | alice | Conditional |
| Product owner | dave | Approve |
| Revisor de seguridad | carol | Approve — test de expiración mergeado |
| SRE / Plataforma | bob | Conditional |

## Decisión

Pase condicional. Dos hallazgos High (alerting, seguridad) bloquean hasta
cerrarse — ambos vencen antes del objetivo de release. Los tres Medium
salen trackeados con owners y fechas.
