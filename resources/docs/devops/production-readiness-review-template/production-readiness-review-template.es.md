# Production Readiness Review: `<Nombre del Servicio / Feature>`

> Revisor: ______ | Fecha: ______ | Estado: Pass / Conditional / Fail
> Owner del servicio: ______ | Equipo: ______ | Objetivo de release: ______

Una casilla solo se marca con un artefacto adjunto — enlace a un dashboard, URL de un runbook, una corrida de tests. "Eso lo tenemos" no cuenta.

---

## 1. Definición del Servicio

| Verificación | Evidencia a adjuntar |
|--------------|----------------------|
| Propósito del servicio documentado; el on-call lo entiende |  |
| Tier del servicio definido (1 / 2 / 3) |  |
| Dependencias upstream y downstream documentadas |  |
| Cada dependencia marcada como hard o soft, con su impacto si falla |  |
| Clasificación de datos definida (Público / Interno / Confidencial / Restringido) |  |

## 2. Arquitectura y Calidad de Código

| Verificación | Evidencia a adjuntar |
|--------------|----------------------|
| Arquitectura revisada por un ingeniero senior o arquitecto |  |
| El código sigue los estándares del equipo: linting, formato, cobertura |  |
| Sin vulnerabilidades conocidas en dependencias |  |
| Los secretos viven en el gestor de secretos, no en archivos de config |  |
| Ningún punto único de fallo sin mitigación documentada |  |

## 3. Testing

| Verificación | Evidencia a adjuntar |
|--------------|----------------------|
| Cobertura unitaria por encima del mínimo del equipo (normalmente 70–80%) |  |
| Tests de integración cubren dependencias externas y rutas críticas |  |
| Load tests confirman que el servicio aguanta el pico esperado |  |
| Inyección de fallos verifica la degradación elegante |  |
| Tests end-to-end cubren el journey del usuario |  |

## 4. Observabilidad

| Verificación | Evidencia a adjuntar |
|--------------|----------------------|
| Métricas RED emitidas: rate, errors, duration |  |
| Logs estructurados, correlados con trace IDs, consultables |  |
| Trazado distribuido en llamadas entre servicios |  |
| Dashboards de salud del servicio y métricas de negocio clave |  |
| Alertas con severidad y umbrales definidos |  |
| Objetivos SLO/SLI definidos para el servicio |  |
| Los logs no filtran secretos ni PII |  |
| El on-call distingue síntomas de causas |  |

## 5. Confiabilidad y Resiliencia

| Verificación | Evidencia a adjuntar |
|--------------|----------------------|
| Endpoint de health check usado por el load balancer |  |
| Circuit breakers o bulkheads contra fallos en cascada |  |
| Timeouts y retries configurados en llamadas externas |  |
| Rate limiting en endpoints públicos o de partners |  |
| Conexiones a base de datos en pool y acotadas |  |
| El servicio degrada con elegancia cuando fallan dependencias |  |

## 6. Despliegue y Release

| Verificación | Evidencia a adjuntar |
|--------------|----------------------|
| Pipeline de CI/CD existe y está en verde |  |
| Deploys automatizados; sin cambios manuales en producción |  |
| Canary o staged rollout para servicios de tier alto |  |
| Feature flags para cambios arriesgados o irreversibles |  |
| Migraciones retrocompatibles o con rollback probado |  |
| Rollback documentado y probado en los últimos 30 días |  |

## 7. Seguridad

| Verificación | Evidencia a adjuntar |
|--------------|----------------------|
| Autenticación y autorización implementadas correctamente |  |
| Validación y sanitización de entrada contra inyección |  |
| TLS 1.2+ obligatorio en tránsito |  |
| Datos sensibles cifrados en reposo |  |
| Revisión de seguridad hecha para cambios de auth, pagos o datos |  |
| Hallazgos de pentest o scan remediados |  |

## 8. Datos y Estado

| Verificación | Evidencia a adjuntar |
|--------------|----------------------|
| Cambios de esquema revisados por impacto en rendimiento |  |
| Backups configurados; restore verificado en los últimos 90 días |  |
| Objetivos de recuperación definidos (RPO/RTO) para datos con estado |  |
| Políticas de retención documentadas y aplicadas |  |
| Requisitos GDPR / CCPA cumplidos para datos de usuario |  |
| Scripts de migración idempotentes o reversibles |  |

## 9. Documentación

| Verificación | Evidencia a adjuntar |
|--------------|----------------------|
| README cubre build, test y ejecución local |  |
| Documentación de API al día (OpenAPI o equivalente) |  |
| Runbooks para deploy, rollback, incidentes comunes y escalación |  |
| Doc de handoff de on-call actualizado con cambios recientes |  |
| ADRs cubren las decisiones de diseño importantes |  |

## 10. Preparación Operacional

| Verificación | Evidencia a adjuntar |
|--------------|----------------------|
| Rotación de on-call cubierta y formada en este servicio |  |
| Los pages llegan a la gente correcta con contexto útil |  |
| Ruta de escalación documentada; contactos verificados |  |
| Runbooks probados por alguien que no los escribió |  |
| Soporte o CX informado del lanzamiento, issues conocidos y cómo escalar |  |
| Verificación post-despliegue definida y automatizada donde se pueda |  |

---

## Notas de Revisión

| Ítem | Hallazgo | Riesgo | ¿Bloquea? | Mitigación / acción | Owner | Fecha |
|------|----------|--------|-----------|---------------------|-------|-------|
| ______ | ______ | High / Medium / Low | Sí / No | ______ | ______ | ______ |

Rúbrica de riesgo:

- **High** — si falla en la primera semana, no puedes detectarlo, no puedes deshacerlo o no llegas a quien lo arregla. Bloquea el lanzamiento: ciérralo, o consigue aceptación de riesgo por escrito del owner del servicio y de SRE.
- **Medium** — degrada la operabilidad o frena la respuesta a incidentes, pero hay workaround. No bloquea: owner y fecha en 30 días.
- **Low** — molestia o pulido; el fallo es visible y recuperable. Trackeado; se revisa en la próxima re-revisión.

Reglas de decisión:

- **Fail** — cualquier High sin owner y fecha, o el owner del servicio discute que el gap sea real. Corrige y reprograma.
- **Conditional** — cada High tiene owner, fecha y una mitigación que el revisor acepta. El lanzamiento sigue; los Medium quedan trackeados.
- **Pass** — ningún High abierto.

## Sign-Off

| Rol | Nombre | Fecha | Decisión |
|-----|--------|-------|----------|
| Owner de ingeniería | ______ | ______ | Approve / Conditional / Block |
| Product owner | ______ | ______ | Approve / Conditional / Block |
| Revisor de seguridad | ______ | ______ | Approve / Conditional / Block |
| SRE / Plataforma | ______ | ______ | Approve / Conditional / Block |
