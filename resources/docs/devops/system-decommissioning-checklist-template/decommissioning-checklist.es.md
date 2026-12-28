# Checklist de baja con evidencia — `<nombre-del-servicio>`

Usa una copia por sistema. Una casilla no está completa porque alguien esté de acuerdo con ella; está completa cuando existe el enlace de evidencia y el criterio de salida es verdadero.

| Campo | Valor |
|---|---|
| Servicio / sistema | `<nombre>` |
| Responsable de la retirada | `<nombre, equipo>` |
| Responsable de negocio | `<nombre, equipo>` |
| Contacto de seguridad / cumplimiento | `<nombre o n/a>` |
| Reemplazo o motivo de retirada | `<enlace o decisión>` |
| Fecha objetivo de apagado | `<fecha>` |
| Fecha de borrado irreversible | `<fecha o explícitamente sin decidir>` |
| Carpeta de evidencia / ticket | `<enlace>` |

## 0. Condiciones de parada

No continúes mientras alguna de estas condiciones sea verdadera.

- [ ] Nadie puede aprobar la retirada. **Evidencia:** `<enlace>`
- [ ] La ruta de reemplazo no es medible para cada carga restante. **Evidencia:** `<enlace>`
- [ ] Los registros obligatorios no pueden leerse sin el sistema que se retira. **Evidencia:** `<prueba de restauración>`
- [ ] Una retención legal, contrato o auditoría bloquea el borrado. **Evidencia:** `<enlace>`
- [ ] El rollback requeriría reconstruir infraestructura o datos desconocidos. **Evidencia:** `<nota de rollback>`

## 1. Alcance y responsables

| Control | Responsable | Evidencia | ¿Reversible? | Criterio de salida | Estado |
|---|---|---|---|---|---|
| Nombra la capacidad exacta que se retira, no solo el host o el repositorio. | `<responsable>` | `<nota de alcance>` | n/a | Consumidores y aprobadores usan la misma frontera. | `<abierto/hecho>` |
| Confirma responsable de negocio, responsable técnico y contacto de incidentes. | `<responsable>` | `<enlace de catálogo>` | n/a | Los tres son personas o equipos concretos. | `<abierto/hecho>` |
| Registra criterios de éxito y excepciones explícitas. | `<responsable>` | `<registro de decisión>` | n/a | Las excepciones tienen responsable y fecha de revisión. | `<abierto/hecho>` |

## 2. Descubre qué sigue dependiendo del sistema

| Control | Responsable | Evidencia | ¿Reversible? | Criterio de salida | Estado |
|---|---|---|---|---|---|
| Analiza logs de acceso durante el tiempo suficiente para cubrir la cadencia de negocio. | `<responsable>` | `<consulta/salida>` | sí | Cada consumidor tiene responsable o queda marcado como desconocido. | `<abierto/hecho>` |
| Busca consumidores batch, mensuales, de cierre trimestral, anuales, reintentos y rutas de fallo. | `<responsable>` | `<salida de scheduler>` | sí | Se cubre al menos una cadencia relevante completa o se firma una excepción. | `<abierto/hecho>` |
| Identifica extractos BI, hojas de cálculo, cuentas de servicio, claves API, webhooks y exportaciones manuales. | `<responsable>` | `<inventario>` | sí | Los consumidores ocultos tienen decisión de migración o apagado. | `<abierto/hecho>` |
| Inspecciona DNS, balanceadores, proxies inversos, colas, schedulers, CI/CD y referencias de IaC. | `<responsable>` | `<scan de inventario>` | sí | Las asociaciones de infraestructura están listadas, no asumidas. | `<abierto/hecho>` |
| Migra o redirige cada consumidor conocido antes de desactivar el acceso. | `<responsable>` | `<enlaces de migración>` | sí | El tráfico conocido de producción es cero o tiene exención explícita. | `<abierto/hecho>` |

## 3. Datos, registros y material de rollback

| Control | Responsable | Evidencia | ¿Reversible? | Criterio de salida | Estado |
|---|---|---|---|---|---|
| Clasifica registros y confirma retención, retención legal, privacidad y obligaciones de borrado. | `<responsable>` | `<aprobación>` | n/a | Las obligaciones son explícitas por clase de dato. | `<abierto/hecho>` |
| Exporta o archiva los datos obligatorios en un formato legible sin el sistema antiguo. | `<responsable>` | `<ubicación de archivo>` | sí | El archivo no requiere la aplicación retirada para abrirse. | `<abierto/hecho>` |
| Restaura una muestra representativa del archivo y registra el resultado. | `<responsable>` | `<prueba de restauración>` | sí | Los datos pueden leerse y conciliarse. | `<abierto/hecho>` |
| Conserva los artefactos necesarios para rollback: configuración, esquemas, imágenes/paquetes, runbooks y notas de acceso. | `<responsable>` | `<paquete de rollback>` | sí | El rollback no depende de que el sistema de producción siga vivo. | `<abierto/hecho>` |
| Define qué se borrará, qué se conservará y cuándo expira cada retención. | `<responsable>` | `<tabla de retención>` | n/a | No quedan entradas ambiguas de «conservar siempre». | `<abierto/hecho>` |

## 4. Identidad, contratos y obligaciones externas

| Control | Responsable | Evidencia | ¿Reversible? | Criterio de salida | Estado |
|---|---|---|---|---|---|
| Inventaría usuarios, grupos SSO, cuentas de servicio, certificados, claves API, tokens y secretos. | `<responsable>` | `<exportación IAM>` | sí | Cada credencial se conserva intencionadamente o entra en cola de revocación. | `<abierto/hecho>` |
| Revisa contratos de proveedores, licencias, suscripciones de soporte, dominios y plazos de preaviso. | `<responsable>` | `<nota contractual>` | sí | Los plazos y responsables de terminación quedan registrados. | `<abierto/hecho>` |
| Notifica a consumidores y stakeholders operativos con fechas, impacto, contacto de rollback y vía de escalado. | `<responsable>` | `<enlace de aviso>` | sí | Los avisos obligatorios se enviaron antes del plazo. | `<abierto/hecho>` |

## 5. Apagado reversible

| Control | Responsable | Evidencia | ¿Reversible? | Criterio de salida | Estado |
|---|---|---|---|---|---|
| Pasa el sistema a solo lectura o desactiva escrituras primero cuando sea posible. | `<responsable>` | `<registro de cambio>` | sí | Las lecturas siguen funcionando o la limitación está aprobada. | `<abierto/hecho>` |
| Detén jobs e integraciones salientes antes de retirar el acceso entrante. | `<responsable>` | `<lista de jobs>` | sí | El sistema deja de escribir en sistemas posteriores. | `<abierto/hecho>` |
| Desactiva el acceso con un control reversible como routing, autenticación o política de red. | `<responsable>` | `<registro de cambio>` | sí | El servicio puede restaurarse sin reconstruirlo. | `<abierto/hecho>` |
| Ejecuta el scream test: observa errores, tickets, reintentos, jobs ocultos y señales de coste/tráfico. | `<responsable>` | `<salida de dashboard/logs>` | sí | La ventana de observación cubre la cadencia acordada. | `<abierto/hecho>` |
| Mantén activo al responsable de rollback y la fecha límite de restauración durante la observación. | `<responsable>` | `<nota de guardia>` | sí | Alguien puede revertir el apagado dentro del tiempo acordado. | `<abierto/hecho>` |

## 6. Borrado irreversible y limpieza

| Control | Responsable | Evidencia | ¿Reversible? | Criterio de salida | Estado |
|---|---|---|---|---|---|
| Confirma el criterio de salida de la observación antes de borrar cualquier cosa irreversible. | `<responsable>` | `<aprobación>` | no | La aprobación referencia la evidencia real de observación. | `<abierto/hecho>` |
| Elimina compute, contenedores, bases de datos, colas, balanceadores, direcciones, discos, snapshots y backups no aprobados para retención. | `<responsable>` | `<cambio/salida>` | no | Los recursos están ausentes o retenidos intencionadamente. | `<abierto/hecho>` |
| Elimina entradas DNS, certificados, health checks, dashboards, reglas de alerta, grupos de logs y etiquetas de coste. | `<responsable>` | `<salida de scan>` | no | Existe evidencia negativa para cada capa. | `<abierto/hecho>` |
| Revoca credenciales y secretos; verifica la revocación en vez de solo solicitarla. | `<responsable>` | `<fallo de autenticación/salida>` | no | Las credenciales antiguas ya no autentican. | `<abierto/hecho>` |
| Elimina o marca como retirado el código, pipelines CI/CD, estado de IaC, configuración de despliegue y referencias documentales. | `<responsable>` | `<pull requests>` | no | La automatización no puede recrear ni redirigir el servicio. | `<abierto/hecho>` |
| Ejecuta el scan de recursos residuales después de la limpieza y adjunta la salida. | `<responsable>` | `<salida de scan>` | no | No hay residuos activos; los elementos en revisión tienen responsable. | `<abierto/hecho>` |

## 7. Cierre y paquete de evidencia

| Control | Responsable | Evidencia | ¿Reversible? | Criterio de salida | Estado |
|---|---|---|---|---|---|
| Verifica facturación y asignación de costes después del siguiente ciclo de factura o informe de costes. | `<responsable>` | `<informe de costes>` | n/a | No queda coste recurrente sin explicación. | `<abierto/hecho>` |
| Actualiza catálogo de servicios, diagramas, mapas de dependencias, runbooks e inventario. | `<responsable>` | `<enlaces>` | n/a | El servicio aparece como retirado, con ubicación de archivo y fecha. | `<abierto/hecho>` |
| Registra la aprobación final de negocio, tecnología, seguridad/cumplimiento y datos cuando sea necesaria. | `<responsable>` | `<sign-off>` | n/a | El sign-off enlaza evidencia, no solo conversación. | `<abierto/hecho>` |
| Registra excepciones, recursos retenidos, fechas de expiración y próxima revisión. | `<responsable>` | `<registro de excepciones>` | n/a | Cada elemento retenido tiene responsable y expiración. | `<abierto/hecho>` |
