# Auditoría post-desmantelamiento — `<service-name>`

Ejecuta esta auditoría después de un ciclo completo de facturación, o después de la cadencia de negocio más larga cubierta por la ventana de observación. No es una segunda pasada de descubrimiento de dependencias. Su trabajo es detectar coste residual, infraestructura recreada, credenciales vivas y huecos de archivo antes de tratar el paquete de evidencia como definitivo.

| Campo | Valor |
|---|---|
| Servicio / sistema | `<nombre>` |
| Responsable de la auditoría | `<nombre, equipo>` |
| Fecha de apagado | `<fecha>` |
| Fecha de auditoría | `<fecha>` |
| Carpeta de evidencia / ticket | `<enlace>` |

## 1. Coste e inventario

| Comprobación | Responsable | Evidencia | Criterio de salida | Estado |
|---|---|---|---|---|
| Conciliar la vista de facturación o costes por tag, cuenta, proyecto o namespace del servicio. | `<responsable>` | `<informe de costes>` | No queda ningún cargo recurrente sin explicación. | `<abierto/hecho>` |
| Reejecutar el scan de recursos residuales contra un inventario normalizado nuevo. | `<responsable>` | `<salida del scan>` | El código de salida es `0`, o cada elemento no limpio tiene retención aprobada y expiración. | `<abierto/hecho>` |
| Comprobar que IaC, CI/CD y configuración de despliegue no pueden recrear DNS, cómputo, jobs ni monitorización. | `<responsable>` | `<enlaces a repo/estado>` | Ninguna referencia activa apunta a la capacidad retirada. | `<abierto/hecho>` |

## 2. Acceso y credenciales

| Comprobación | Responsable | Evidencia | Criterio de salida | Estado |
|---|---|---|---|---|
| Probar credenciales, certificados, tokens o rutas representativas de service accounts antiguas. | `<responsable>` | `<evidencia de autenticación fallida>` | El acceso falla porque fue revocado, no porque la ruta de red esté caída. | `<abierto/hecho>` |
| Confirmar que grupos SSO, revisiones de permisos, rotación de secretos y entradas de vault ya no conceden acceso. | `<responsable>` | `<export IAM/vault>` | No queda ningún permiso sin explicación. | `<abierto/hecho>` |
| Verificar que integraciones de vendor, webhooks, APIs y callbacks están desactivadas o expiradas. | `<responsable>` | `<evidencia vendor/webhook>` | Ningún sistema externo puede seguir escribiendo por la integración antigua. | `<abierto/hecho>` |

## 3. Registros y recuperación

| Comprobación | Responsable | Evidencia | Criterio de salida | Estado |
|---|---|---|---|---|
| Abrir una muestra nueva del archivo sin usar la aplicación retirada. | `<responsable>` | `<prueba de recuperación>` | La muestra es legible y concilia con los registros esperados. | `<abierto/hecho>` |
| Confirmar que expiraciones de retención, legal holds, obligaciones de privacidad y responsables de borrado siguen siendo correctos. | `<responsable>` | `<tabla de retención>` | Cada elemento retenido tiene responsable y fecha de expiración o revisión. | `<abierto/hecho>` |
| Borrar solo el material de rollback cuya retención expiró y cuya destrucción está aprobada. | `<responsable>` | `<registro de borrado>` | Ningún artefacto de rollback se borra antes de su fecha aprobada. | `<abierto/hecho>` |

## 4. Memoria operativa

| Comprobación | Responsable | Evidencia | Criterio de salida | Estado |
|---|---|---|---|---|
| Confirmar que dashboards, alertas, checks sintéticos, documentación de guardia y mapas de dependencias ya no presentan el servicio como activo. | `<responsable>` | `<enlaces/capturas>` | Ninguna ruta operativa activa depende del sistema retirado. | `<abierto/hecho>` |
| Revisar screams, tickets, reintentos o workarounds manuales registrados después del apagado. | `<responsable>` | `<consulta de incidentes/tickets>` | Cada señal está cerrada como esperada, migrada o aceptada con responsable. | `<abierto/hecho>` |
| Actualizar la lápida con el resultado de la auditoría, excepciones y próxima fecha de revisión. | `<responsable>` | `<enlace catálogo/wiki>` | Un ingeniero futuro puede saber qué pasó sin resucitar el sistema. | `<abierto/hecho>` |

## Resultado de la auditoría

- Resultado: `<correcto / correcto con excepciones / fallido>`
- Excepciones abiertas: `<enlaces o ninguna>`
- Próxima fecha de revisión: `<fecha o n/a>`
- Aprobación final: `<nombre, rol, fecha>`
