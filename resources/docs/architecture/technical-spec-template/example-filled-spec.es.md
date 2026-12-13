# Especificación Técnica: Migración de Validación a Orders Service v2

| Campo | Valor |
|---|---|
| Estado | aprobada |
| Versión | 1.2 |
| Responsable | Maya Chen |
| Revisores | Priya Shah, Tomás Vega, Alex Romero |
| Fecha de aprobación | 2026-01-20 |
| Fuente de requisitos | PRODUCT-4821, feature spec v1.4 |

## 1. Contexto y Alcance

Hoy checkout valida los payloads de pedidos en tres lugares: el servicio de checkout web, el adaptador de API mobile y un worker de importación batch. Las reglas se fueron desalineando. En noviembre de 2025, el 1,8% de los checkouts fallidos venía de diferencias de validación, no de problemas reales de inventario o pago.

Esta spec cubre el traslado de la validación de checkout de clientes al endpoint de validación de Orders Service v2. Aplica a checkout web y mobile. No cambia importaciones batch, autorización de pagos, reserva de inventario ni cálculo de precios.

Los requisitos vienen de PRODUCT-4821 versión 1.4, aprobado por producto el 2026-01-09.

## 2. Objetivos y No Objetivos

### Objetivos

- Dar a checkout web y mobile una sola ruta de validación con un solo contrato de errores.
- Permitir trazar cada decisión de validación al payload, la versión de reglas y la respuesta del servicio.
- Hacer el rollout sin aumentar la tasa de fallos ni la latencia p95 por encima del presupuesto acordado.

### No Objetivos

- Rediseñar la reserva de inventario o la asignación de stock.
- Cambiar la autorización de pagos o los controles antifraude.
- Backfillear decisiones históricas de validación.
- Exponer el endpoint como API pública para partners en esta fase.

## 3. Requisitos

### Requisitos funcionales

| ID | Requisito | Fuente |
|---|---|---|
| FR-1 | Orders Service expone `POST /v2/orders/validate` con resultado normalizado de aceptación/rechazo y códigos de error legibles por máquina. | PRODUCT-4821 |
| FR-2 | Checkout usa el resultado de validación de Orders Service antes de la autorización de pago y conserva el copy de errores visible para usuarios. | PRODUCT-4821 |
| FR-3 | Cada respuesta de validación lleva un `validation_id` que soporte puede usar para encontrar la decisión en logs. | Revisión de soporte 2026-01-12 |

### Requisitos no funcionales

| ID | Requisito | Objetivo | Verificación |
|---|---|---|---|
| NFR-1 | La latencia añadida al checkout por validación se mantiene baja. | p95 de latencia añadida inferior a 75 ms a 600 requests/s | Prueba de carga en staging con payloads parecidos a producción |
| NFR-2 | Los fallos de validación causados por errores del servicio quedan dentro del error budget de checkout. | inferior al 0,20% de intentos de checkout durante 7 días | Dashboard de canary comparando tasas de error por cohorte |

## 4. Diseño Propuesto

### Resumen

Orders Service es dueño de la orquestación de validación. Checkout envía el payload normalizado del pedido a `POST /v2/orders/validate` antes de la autorización de pago. El endpoint ejecuta validación de esquema, feature checks del tenant, elegibilidad de inventario y compatibilidad de versión de precios en una sola request. Devuelve `valid`, una lista de violaciones legibles por máquina, la versión activa del rule set y un `validation_id`.

Checkout trata las violaciones corregibles por el usuario como un checkout fallido con el copy actual. Trata timeouts y respuestas 5xx como fallos de infraestructura y usa la ruta local actual solo mientras el flag de rollout permita fallback. Ese fallback es temporal; mantenerlo para siempre conservaría justo la deriva que este proyecto intenta eliminar.

### Datos y contratos

El contrato de respuesta es pequeño y aditivo:

```json
{
  "valid": false,
  "validation_id": "val_01JZK0M2C6",
  "rule_set_version": "2026.01.2",
  "violations": [
    {"code": "INVENTORY_UNAVAILABLE", "field": "items[2].sku", "retryable": false}
  ]
}
```

`validation_id` se guarda en el log del intento de checkout. Los payloads no se escriben en logs de aplicación; el registro de validación guarda solo hash del payload, versión de reglas, código de resultado, latencia y tenant ID.

### Modos de fallo

| Fallo | Detección | Comportamiento |
|---|---|---|
| Timeout de Orders Service después de 250 ms | timeout del cliente de checkout y métrica `validation.timeout` | Durante el rollout, vuelve a validación local si el flag lo permite; si no, falla el checkout con error reintentable. |
| Dependencia de inventario no disponible | health check de dependencia y alerta por pico de violaciones | Devuelve `DEPENDENCY_UNAVAILABLE`; checkout lo trata como fallo de infraestructura reintentable. |
| Versión de rule set incompatible | header de respuesta y métrica de deployment | Alerta al equipo propietario; no mezcla versiones de reglas dentro de una misma validación. |

## 5. Registro de Decisiones

| ID | Opción | Trade-off | Decisión |
|---|---|---|---|
| ALT-1 | Mantener la validación en checkout como librería compartida | Menor costo de red, pero web, mobile y batch siguen desalineándose cuando las versiones despliegan en momentos distintos; rechazada porque el fallo principal que queremos eliminar es el version skew. | Rechazada |
| ALT-2 | Validar de forma asíncrona con un evento de pedido creado | Elimina latencia síncrona, pero checkout no puede decirle al usuario si el pedido es aceptable antes del pago; rechazada porque la validación forma parte de la decisión previa al pago. | Rechazada |
| ALT-3 | Mover la validación detrás de un endpoint síncrono de Orders Service | Añade una llamada de red y una nueva dependencia de disponibilidad, pero crea un solo punto de decisión y un contrato trazable. | Aceptada |

## 6. Preocupaciones Transversales

- Seguridad y privacidad: el endpoint exige la identidad service-to-service actual. Los registros de validación guardan hash del payload, no payload de cliente ni datos de pago.
- Observabilidad: emite métricas `validation.duration`, `validation.result`, `validation.fallback` y errores de dependencia etiquetadas por cohorte, versión de rule set y tipo de tenant. Los logs incluyen `validation_id`.
- Rendimiento y escalabilidad: el endpoint debe cumplir el presupuesto de latencia de NFR-1 a 600 requests/s. Las lecturas de inventario usan la cache read-through actual con TTL de 5 segundos.
- Costo: el costo adicional esperado es de dos réplicas de Orders Service en producción; no hay datastore nuevo ni dependencia de vendor.

## 7. Rollout, Migración y Rollback

### Rollout

1. Desplegar el endpoint en dark mode y repetir payloads de validación con forma de producción en staging durante cinco días laborables.
2. Activar validación shadow para el 100% de intentos de checkout sin cambiar comportamiento; comparar resultados durante tres días.
3. Activar validación autoritativa para tenants internos y después para 1%, 10%, 25%, 50% y 100% del tráfico de checkout. Mantener cada paso al menos 24 horas, excepto los dos primeros, que pueden acortarse si los dashboards siguen limpios.
4. Eliminar la ruta de fallback una release completa después del 100% si el uso de fallback queda por debajo del 0,05% de intentos.

### Migración

No hace falta migración de datos históricos. Checkout web y mobile se mueven detrás del mismo feature flag. La importación batch conserva su ruta actual y queda explícitamente fuera de alcance.

### Rollback

Disparador de rollback: la tasa de fallos de checkout causada por el servicio supera el 0,20% durante cualquier ventana de 15 minutos, el p95 de latencia añadida permanece por encima de 75 ms durante 30 minutos, o se confirma un pedido aceptado con reglas mezcladas.

Acción de rollback: deshabilitar `orders_validation_authoritative` para la cohorte afectada. Checkout vuelve inmediatamente a la ruta local de validación anterior. Los registros de validación ya escritos quedan como evidencia de solo lectura; no hace falta rollback de datos. El owner de la release puede ejecutar el cambio de flag sin desplegar.

## 8. Pruebas y Aceptación

| Requisito | Prueba o verificación de aceptación |
|---|---|
| FR-1 | Contract tests cubren payloads válidos, inválidos, malformados y con campos desconocidos contra `POST /v2/orders/validate`. |
| FR-2 | Tests end-to-end de checkout demuestran que el copy visible no cambia en los diez fallos de validación más comunes. |
| FR-3 | Test de integración sigue un `validation_id` desde la respuesta hasta el log del intento de checkout y el registro de validación. |
| NFR-1 | Prueba de carga en staging a 600 requests/s mantiene el p95 de latencia añadida por debajo de 75 ms durante tres corridas consecutivas de 20 minutos. |
| NFR-2 | La aceptación de canary compara cohortes después de cada paso; la tasa de fallos causada por el servicio debe quedar por debajo del 0,20% durante 7 días. |

## 9. Riesgos y Preguntas Abiertas

### Riesgos

| Riesgo | Impacto | Mitigación | Responsable |
|---|---|---|---|
| El fallback de validación oculta inestabilidad recurrente del servicio | Checkout parece sano mientras la deriva continúa | Alertar sobre uso de fallback y eliminarlo después de la ventana de estabilización. | Maya |
| La cache de inventario devuelve elegibilidad obsoleta | Los pedidos fallan después en reserva | Mantener TTL en 5 segundos y medir picos de violaciones tras deploys. | Tomás |
| Soporte no puede conectar fallos de validación con intentos de checkout | Triage de incidentes más lento | Incluir `validation_id` en los detalles de checkout visibles para soporte antes del 1% de rollout. | Priya |

### Preguntas Abiertas

| ID | Pregunta | Responsable | Fecha límite |
|---|---|---|---|
| OQ-1 | ¿El tráfico sandbox de partners debería usar el mismo endpoint antes de abrir el alcance de API pública? | Priya | 2026-02-06 |

## 10. Registro de Cambios

| Versión | Fecha | Cambio | Autor |
|---|---|---|---|
| 0.9 | 2026-01-15 | Borrador inicial de revisión con rollout de validación shadow. | Maya |
| 1.0 | 2026-01-20 | Aprobada después de la revisión de diseño. | Maya |
| 1.2 | 2026-01-24 | Añadido criterio de eliminación de fallback y riesgo de trazabilidad para soporte. | Maya |
