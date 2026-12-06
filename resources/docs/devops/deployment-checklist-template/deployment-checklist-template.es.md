# Expediente de release de despliegue — `<servicio>` `<versión>`

Usa un expediente por release. Un checkbox no está completo hasta que la columna de evidencia contiene un enlace, ID, valor medido o decisión con responsable.

## 0. Identidad del release

| Campo | Evidencia |
|---|---|
| Servicio / versión | `<servicio>` / `<versión>` |
| Entorno | `production` |
| Nivel de riesgo | `routine` / `extended` / `first-go-live` |
| Digest del artefacto | `sha256:<digest-de-64-caracteres>` |
| SHA de commit / PR | `<commit>` / `<url-del-pull-request>` |
| Ejecución del pipeline | `<url-del-pipeline>` |
| Deployer / aprobador | `<nombre>` / `<nombre>` |
| On-call / responsable de rollback | `<nombre>` / `<nombre>` |
| Ventana planificada | `<inicio>` → `<fin>` |

## 1. Alcance y acciones irreversibles

- [ ] Superficie visible para usuarios o con impacto en ingresos identificada: `<alcance>`
- [ ] Acciones irreversibles listadas: emails enviados, datos escritos, migraciones destructivas, efectos externos o `ninguna`
- [ ] Si hay migración, regla de compatibilidad escrita: el código viejo puede correr contra el nuevo esquema durante `<N>` minutos
- [ ] Objetivo de rollback exacto: `<image-tag-o-release>`
- [ ] Responsable de rollback acordado antes del despliegue: `<nombre>`

## 2. Evidencia previa al despliegue

- [ ] CI pasó para el commit exacto: `<url-del-pipeline>`
- [ ] El digest del artefacto en el registry coincide con la identidad del release: `<digest-o-url-del-registry>`
- [ ] ID de backup/snapshot registrado: `<snapshot-id>`
- [ ] Fecha de la última restauración probada: `<fecha>`; responsable: `<nombre>`
- [ ] ID de migración registrado o `not applicable`: `<migration-id>`
- [ ] Duración de la migración medida con datos similares a producción: `<minutos>`; entorno: `<staging/snapshot>`
- [ ] Reversibilidad de la migración declarada: `reversible` / `forward-fix only` / `not reversible`
- [ ] Tasa de error baseline: `<porcentaje>` durante `<ventana>`
- [ ] Latencia p95/p99 baseline: `<ms>` durante `<ventana>`
- [ ] Métrica de negocio baseline: `<métrica>` = `<valor>` durante `<ventana>`
- [ ] Trigger de rollback escrito con números y time-box: `<trigger>`
- [ ] Time-box de rollback acordado: `<minutos>` minutos
- [ ] Enlaces a dashboards/logs/queries preparados: `<enlaces>`
- [ ] Actualización a stakeholders gestionada con la plantilla de comunicación de rollout: `<url-del-hilo-o-ticket>`

## 3. Registro de ejecución

| Hora (UTC) | Paso | Tráfico | Evidencia / enlace | Resultado |
|---|---:|---:|---|---|
| `<hora>` | inicio | `0%` | `<enlace>` | `<resultado>` |
| `<hora>` | primera etapa | `<porcentaje>` | `<enlace>` | `<resultado>` |
| `<hora>` | promoción/espera/rollback | `<porcentaje>` | `<enlace>` | `<resultado>` |

- [ ] Orden de despliegue seguido: `<migration-first/code-first/parallel>` porque `<razón>`
- [ ] No hubo cambios manuales fuera del pipeline registrado, o la excepción queda documentada aquí: `<excepción>`

## 4. Verificación y observación

- [ ] Smoke tests pasaron contra producción: `<url-de-la-ejecución>`
- [ ] Tasa de error después de `<N>` minutos: `<valor>` vs baseline `<valor>`
- [ ] p95/p99 después de `<N>` minutos: `<valor>` vs baseline `<valor>`
- [ ] Métrica de negocio después de `<N>` minutos: `<valor>` vs baseline `<valor>`
- [ ] Logs/trazas revisados buscando nuevas firmas de error: `<url-de-query>`
- [ ] Duración de observación elegida según nivel de riesgo: `<minutos>`
- [ ] Estado de feature flag registrado: `<flag>` = `<estado>`
- [ ] Cleanup o paso contract programado, si aplica expand-and-contract: `<ticket-o-fecha>`

## 5. Decisión y cierre

| Decisión | Valor |
|---|---|
| Estado final | `promoted` / `rolled back` / `forward-fixed` |
| Tiempo de detección + decisión | `<minutos>` |
| Tiempo de ejecución del rollback, si se usó | `<minutos>` |
| ¿El rollback entró en el time-box? | `yes` / `no` / `not used` |
| Sign-off del deployer | `<nombre, timestamp>` |
| Sign-off del on-call | `<nombre, timestamp>` |
| Responsable de seguimiento | `<nombre>` |
| Enlace a post-incident o review | `<url-o-none>` |

Companion machine-readable: conserva los mismos datos en `release-record.yaml` y valídalo con `python validate-release-record.py release-record.yaml` antes de cerrar el release.
