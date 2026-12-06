# Expediente de release de despliegue — api-billing v2.4.0

Solo es un ejemplo. Las URLs de pipeline, dashboard y logs usan el dominio reservado `.invalid` para que no puedan confundirse con evidencia real de producción.

## 0. Identidad del release

| Campo | Evidencia |
|---|---|
| Servicio / versión | `api-billing` / `v2.4.0` |
| Entorno | `production` |
| Nivel de riesgo | `extended` — migración de esquema más comportamiento cercano a pagos |
| Digest del artefacto | `sha256:7f3c9a42d16f4d5f9d31d04d9320a60f8df116cc4e5a37b44a48a0aa5e33df19` |
| SHA de commit / PR | `9d41c7e2f8a1b3d4c5e6f708192a3b4c5d6e7f80` / `https://github.example.invalid/api-billing/pull/812` |
| Ejecución del pipeline | `https://ci.example.invalid/api-billing/pipelines/48213` |
| Deployer / aprobador | Maya Chen / Luis Ortega |
| On-call / responsable de rollback | Priya Nair / Luis Ortega |
| Ventana planificada | 2026-11-29 17:00 → 19:00 UTC |

## 1. Alcance y acciones irreversibles

- [x] Superficie visible o con impacto en ingresos identificada: transiciones de estado de facturas y generación de PDF
- [x] Acciones irreversibles listadas: nuevas filas pueden usar el estado `dispute_opened`; no hay migración destructiva ni email a clientes en este release
- [x] Regla de compatibilidad escrita: el código viejo puede correr contra el esquema aditivo durante 120 minutos
- [x] Objetivo de rollback exacto: `api-billing:v2.3.2`
- [x] Responsable de rollback acordado antes del despliegue: Luis Ortega

## 2. Evidencia previa al despliegue

- [x] CI pasó para el commit exacto: pipeline `48213`
- [x] Digest del artefacto en registry coincide con la identidad del release: digest terminado en `5e33df19`
- [x] ID de backup/snapshot registrado: `snap-api-billing-20261129-pre-v240`
- [x] Fecha de la última restauración probada: 2026-11-28 17:35 UTC; responsable: Priya Nair
- [x] ID de migración registrado: `20261128_add_invoice_dispute_state`
- [x] Duración medida con datos similares a producción: 6.4 minutos en un snapshot con 2.1m de filas de facturas
- [x] Reversibilidad declarada: reversible porque solo añade una columna nullable y el backfill es idempotente
- [x] Tasa de error baseline: 0.18% durante las 24 horas anteriores
- [x] Latencia p95 baseline: 412 ms durante las 24 horas anteriores
- [x] Métrica de negocio baseline: `successful_invoices_per_minute` = 83.5 en la misma hora del día laborable anterior
- [x] Trigger de rollback: tasa de error sobre 0.75% por 3 minutos, p95 sobre 650 ms por 5 minutos o facturas correctas caídas más de 15% respecto al baseline
- [x] Time-box de rollback acordado: 15 minutos
- [x] Enlaces a dashboards/logs/queries preparados: dashboard de release y query de logs acotada al release
- [x] Actualización a stakeholders gestionada en el hilo del release: `https://chat.example.invalid/api-billing/releases/2026-11-29-v240`

## 3. Registro de ejecución

| Hora (UTC) | Paso | Tráfico | Evidencia / enlace | Resultado |
|---|---:|---:|---|---|
| 17:04 | job de migración | 0% | migration job `migrate-48213-01` | pasó en 5.9 minutos |
| 17:12 | canary | 5% | dashboard de release | espera de 10 minutos |
| 17:25 | segunda etapa | 25% | dashboard de release | espera de 20 minutos |
| 17:49 | promoción | 100% | evento de despliegue `deploy-48213-prod` | promovido |

- [x] Orden de despliegue seguido: migración primero porque el cambio de esquema era aditivo y el código viejo lo toleraba
- [x] No hubo cambios manuales fuera del pipeline registrado

## 4. Verificación y observación

- [x] Smoke tests pasaron contra producción: `smoke-48213-prod`
- [x] Tasa de error después de 30 minutos: 0.21% vs baseline 0.18%
- [x] p95 después de 30 minutos: 438 ms vs baseline 412 ms
- [x] Métrica de negocio después de 30 minutos: 86.1 facturas correctas/minuto vs baseline 83.5
- [x] Logs/trazas revisados buscando nuevas firmas de error: sin errores nuevos de `invoice_state` en la query del release
- [x] Ventana de observación elegida por nivel de riesgo: 120 minutos
- [x] Estado de feature flag registrado: `invoice-dispute-state` = `internal-users`
- [x] Cleanup programado: quitar la rama transitoria del serializer en ticket `BILL-1042`, con fecha 2026-12-13

## 5. Decisión y cierre

| Decisión | Valor |
|---|---|
| Estado final | promoted |
| Tiempo de detección + decisión | 4 minutos para la revisión del canary al 5% |
| Tiempo de ejecución del rollback | no se usó |
| ¿El rollback entró en el time-box? | no se usó |
| Sign-off del deployer | Maya Chen, 2026-11-29 18:42 UTC |
| Sign-off del on-call | Priya Nair, 2026-11-29 18:45 UTC |
| Responsable de seguimiento | Luis Ortega |
| Enlace a post-incident o review | none — no se abrió incidente |

La copia machine-readable de este ejemplo es `release-record.good.yaml`. Pasa `validate-release-record.py`.
