# Runbook de rotación de claves de cifrado — `<organización-o-sistema>`

## 0. Cabecera de la rotación

| Campo | Valor |
|-------|-------|
| Nombre de la rotación | `<clave-o-sistema>-rotación-<yyyymmdd>` |
| Responsable del runbook | `<nombre>` — decide go/no-go |
| Responsable suplente | `<nombre>` — actúa si el responsable no responde |
| Canal de comunicación | `<#canal-o-puente>` |
| Ventana de ejecución | `<inicio>` → `<fin>` `<zona-horaria>` |
| Fecha límite de rollback | `<hora>` — después de este punto, se corrige hacia adelante |
| Fecha límite de retirada de la clave antigua | `<fecha-hora>` — nunca antes de pasar la verificación |
| Ticket de cambio/incidente | `<enlace>` |

Publica en el canal el inicio, las decisiones de gate, los resultados de verificación,
la retirada y el cierre. Adjunta salidas; no escribas “revisado” sin evidencia.

## 1. Clasifica la clave antes de tocar nada

Un plan de rotación está mal si el mecanismo está mal. Completa primero esta tabla.
Si una fila no corresponde a un único mecanismo, divide la rotación.

| Campo | Valor |
|-------|-------|
| Identidad de la clave | `<ARN / nombre de clave / kid / fingerprint>` |
| Propósito de la clave | `<cifrar / descifrar / firmar / verificar / envolver / desenvolver>` |
| Algoritmo y tipo | `<simétrica / asimétrica / HMAC / adyacente a certificado>` |
| Proveedor o almacén | `<AWS KMS / GCP KMS / Azure Key Vault / Vault / HSM / aplicación>` |
| Mecanismo de rotación | `<gestionado-transparente / rewrap / re-cifrado / solapamiento-jwks / consumidor-coordinado>` |
| ¿Requiere migración de datos? | `<no / solo rewrap / re-cifrado completo / no aplica>` |
| Versión activa para cifrar/firmar | `<versión>` |
| Versiones permitidas para descifrar/verificar | `<versiones>` |
| Consumidores | `<servicios, jobs, integradores externos>` |
| Dependencia de backup/restore | `<backups u objetos inmutables que deben seguir siendo legibles>` |

### Selector de mecanismo

| Si la clave es... | Usa... | No asumas... |
|-------------------|--------|--------------|
| Clave simétrica de KMS cloud con rotación gestionada de material | Rotación gestionada transparente | Que debes reescribir los ciphertexts existentes |
| KEK que envuelve DEKs de aplicación | Migración de rewrap | Que rotar la KEK reescribe mágicamente las DEKs almacenadas |
| Clave de cifrado a nivel de aplicación sin separación envelope | Re-cifrado por lotes | Que decrypt/re-encrypt es lo mismo que rewrap |
| Clave de firma JWT/JWKS | Solapamiento de publicar antes de firmar | Que los consumidores recargan JWKS de inmediato |
| Clave HMAC o de verificación compartida | Despliegue coordinado de consumidores | Que ambas partes pueden cambiar en el mismo segundo exacto |
| Par certificado TLS/clave privada | Runbook de renovación de certificados | Que la rotación de certificados es el mismo problema que la de KMS |

## 2. Inventario y radio de impacto

| Clave | Entorno | Mecanismo | Consumidor | Datos/backups que dependen de ella | Responsable | Gate de retirada |
|-------|---------|-----------|------------|------------------------------------|-------------|------------------|
| `<id>` | `<prod>` | `<mecanismo>` | `<servicio>` | `<tablas/buckets/backups>` | `<equipo>` | `<gate objetivo>` |

Completa esto antes de la ventana. Los consumidores desconocidos son un no-go, no
un detalle para descubrir durante el rollback.

## 3. Gates previos

- [ ] La fila de mecanismo de la sección 1 está completa y revisada por el responsable de la clave.
- [ ] Los identificadores actuales de clave/versión están registrados exactamente; aliases y referencias directas están diferenciados.
- [ ] Los consumidores están desplegados con soporte para el estado de solapamiento antes de la ventana.
- [ ] La rotación se ensayó contra staging o un drill local con una forma de datos comparable.
- [ ] Los requisitos de restauración son explícitos: backups, archivos, réplicas y objetos inmutables incluidos.
- [ ] Rate limits y throughput por lote están estimados; el throttling se trata como un riesgo de calendario.
- [ ] Responsable de rollback, fecha límite y punto de no retorno están escritos.
- [ ] La retirada del material antiguo está bloqueada hasta que pasen los gates de la sección 7.
- [ ] El audit logging está activo para uso de claves, acciones administrativas y errores de decrypt/verify.
- [ ] Los contactos de emergencia de consumidores externos están confirmados si la verificación depende de ellos.

## 4. Procedimiento de rotación por mecanismo

Usa solo la subsección que coincida con la sección 1. Elimina las demás de la copia de ejecución.

### 4A. Rotación gestionada transparente en KMS cloud

Úsala cuando el proveedor rota material bajo una identidad de clave estable y mantiene
el material antiguo disponible para descifrar.

```bash
# Ejemplo de AWS KMS: clave simétrica gestionada por el cliente con material generado por AWS
aws kms enable-key-rotation \
  --key-id <key-id-or-arn> \
  --rotation-period-in-days <days>

aws kms get-key-rotation-status --key-id <key-id-or-arn>
```

Checklist de ejecución:

- [ ] Confirma que la clave es elegible para rotación gestionada. No apliques esta ruta a claves asimétricas, HMAC, de material importado o de custom store salvo que el proveedor lo soporte explícitamente.
- [ ] Registra ARN/key ID antes y después de la rotación; deben permanecer estables.
- [ ] Verifica que las aplicaciones siguen referenciando la identidad o alias estable.
- [ ] Ejecuta smoke tests de encrypt/decrypt o sign/verify después del evento de rotación.
- [ ] Revisa CloudTrail/logs del proveedor para el evento de rotación y errores de decrypt.
- [ ] No ejecutes una migración de datos salvo que una política, crypto-erasure o cambio de formato lo exija de forma independiente.

Rollback significa detener futuras rotaciones automáticas cuando aplique e investigar
los fallos de consumidores. No significa revertir una rotación transparente ya
completada ni restaurar material de clave exportado.

### 4B. Migración de rewrap para envelope encryption

Úsala cuando las DEKs están envueltas por una KEK y el formato de ciphertext registra la versión de la KEK.

- [ ] Crea la nueva versión de KEK y mantén la versión antigua con capacidad de descifrado.
- [ ] Cuenta filas/objetos por versión de clave antes de empezar.
- [ ] Ejecuta un lote pequeño y verifica la capacidad de descifrado antes de escalar.
- [ ] Migra en lotes que confirmen de forma atómica. Un lote interrumpido debe confirmarse completo o revertirse completo.
- [ ] Al reanudar, vuelve a consultar el conjunto de la versión antigua; no uses una checklist de cliente como fuente de verdad.
- [ ] Registra throughput, throttling y fallos por lote.
- [ ] Después de migrar, demuestra que ninguna escritura nueva usa la versión antigua.
- [ ] Mantén la clave antigua con capacidad de descifrado hasta que pase la sección 7.

Tabla de evidencia de lotes:

| Lote | Filas/objetos | Inicio | Fin | Fallidos | Reintentados | Evidencia |
|------|---------------|--------|-----|----------|--------------|-----------|
| `<n>` | `<cantidad>` | `<hora>` | `<hora>` | `<cantidad>` | `<cantidad>` | `<enlace-log>` |

### 4C. Migración con re-cifrado completo

Úsala solo cuando rewrap sea imposible: ciphertexts heredados sin metadata de clave,
cambio del formato de datos o movimiento del plaintext a otra construcción criptográfica.

- [ ] Trata la exposición del plaintext como un riesgo: minimiza tiempo en memoria, aislamiento de proceso y acceso de operadores.
- [ ] Haz que la migración sea idempotente. Una fila/objeto ya escrito con la nueva clave debe omitirse o sobrescribirse con una salida equivalente y segura.
- [ ] Escribe un marcador de versión con cada ciphertext migrado.
- [ ] Verifica cada lote descifrando una muestra con la nueva clave y comparando checksums o invariantes de aplicación.
- [ ] Planifica interrupciones: los lotes parciales no deben dejar estado mezclado sin una forma de reanudar.
- [ ] Estima llamadas KMS/API por elemento y compáralas con los rate limits antes de elegir paralelismo.
- [ ] No retires la clave antigua hasta migrar los backups que deben seguir siendo legibles o excluirlos deliberadamente con aprobación.

### 4D. Rotación de clave de firma JWT/JWKS

Úsala cuando los verificadores consumen claves públicas mediante JWKS u otro mecanismo equivalente de distribución.

Cronología:

1. Genera la nueva clave de firma y asigna un `kid` único.
2. Publica la nueva clave pública en JWKS mientras la clave pública antigua permanece presente.
3. Despliega/actualiza verificadores para que puedan ver ambas claves.
4. Cambia los firmantes a la nueva clave privada y al nuevo `kid`.
5. Mantén publicada la clave pública antigua durante la ventana de solapamiento calculada.
6. Retira la clave pública antigua solo después de esa ventana y de pasar la verificación.

Cálculo del solapamiento:

```text
ventana de publicación previa >= TTL máximo real de caché JWKS
ventana de retirada tras la última firma con la clave antigua >= lifetime máximo del token + skew de reloj permitido
presupuesto total conservador = TTL de caché + lifetime del token + skew de reloj
```

Usa el total conservador solo cuando el procedimiento limite el cambio del firmante
a la ventana de publicación previa. Si no, mantén la clave pública antigua hasta
poder establecer la última firma posible con esa clave.

| Campo | Valor |
|-------|-------|
| `kid` antiguo | `<kid>` |
| `kid` nuevo | `<kid>` |
| Nueva clave pública publicada a las | `<hora>` |
| Firmante cambiado a las | `<hora>` |
| TTL máximo observado de caché | `<segundos>` |
| Lifetime máximo del token | `<segundos>` |
| Margen de skew de reloj | `<segundos>` |
| Hora segura más temprana de retirada | `<hora>` |

Verificación:

- [ ] JWKS contiene ambas claves durante el solapamiento y no tiene `kid` duplicados.
- [ ] Los tokens firmados antes del cambio siguen verificando con el `kid` antiguo.
- [ ] Los tokens firmados después del cambio verifican con el `kid` nuevo.
- [ ] Los logs de verificadores no muestran picos de `kid` desconocido o errores de validación de firma.
- [ ] Los consumidores externos confirmaron la actualización de caché o ya transcurrió su TTL documentado.

### 4E. Clave de verificación compartida coordinada

Úsala para secretos HMAC, claves de firma de webhooks o claves copiadas a sistemas controlados por otro equipo o proveedor.

- [ ] Prefiere verificación dual sobre corte sincronizado: los receptores aceptan clave antigua y nueva durante una ventana acotada.
- [ ] Cambia primero el emisor solo después de que los receptores anuncien verificación dual.
- [ ] Registra cada consumidor externo y su canal de confirmación.
- [ ] Mantén una configuración break-glass de rollback del emisor hasta que cierre la ventana.
- [ ] No cuentes “mensaje enviado” como verificación; cuenta la validación correcta en el receptor.

## 5. Registro de ejecución

| Hora | Paso | Responsable | Resultado | Evidencia |
|------|------|-------------|-----------|-----------|
| `<hora>` | `<paso>` | `<nombre>` | `<pass/fail>` | `<enlace-o-salida>` |

## 6. Rollback y condiciones de parada

Detén y reevalúa si ocurre cualquiera de estas situaciones:

- la tasa de errores de decrypt/verify supera `<umbral>` durante `<duración>`;
- aparecen errores de clave/versión desconocida en logs de consumidores;
- el throughput de migración hace imposible terminar antes de la fecha límite de rollback;
- un lote no puede hacerse atómico o reanudable;
- los consumidores externos no pueden confirmar soporte de solapamiento.

Rollback por fase:

| Fase alcanzada | Acción de rollback | Estado de datos/claves que preservar |
|----------------|--------------------|---------------------------------------|
| Antes de usar la nueva clave | Detener; no hace falta cambio en consumidores | Clave existente intacta |
| Solapamiento activo, migración incompleta | Mantener la clave antigua con capacidad de descifrado; detener nuevas escrituras si hace falta | No borrar datos ni versiones parcialmente migradas |
| Migración completa, clave antigua aún activa para decrypt | Mantener la clave antigua; investigar antes de reintentar la retirada | Rollback completo posible |
| Clave antigua retirada | No hay rollback a la clave antigua; restaurar desde backup aprobado o corregir hacia adelante | Punto de no retorno |

En una rotación por compromiso, nunca hagas “rollback” a la clave comprometida. Avanza
hacia otra clave limpia y amplía la revocación/invalidación.

## 7. Gates de verificación y retirada

Retira o deshabilita material antiguo solo cuando todas las filas aplicables estén en verde.

| Gate | Evidencia requerida | Pasa |
|------|---------------------|------|
| Conteo por versión de clave | `count(old_version)=0` en datos vivos, o excepciones documentadas | [ ] |
| Muestra de decrypt/verify | Una muestra de cada clase de datos pasa con el keyring actual | [ ] |
| Nuevas escrituras | Ningún ciphertext/token nuevo usa la clave antigua durante `<ventana>` | [ ] |
| Salud de consumidores | Sin picos de `kid` desconocido, decrypt o validación de firma | [ ] |
| Backups/datos inmutables | Migrados, eximidos con aprobación o clave antigua retenida para restore | [ ] |
| Consumidores externos | Confirmados o ventana de caché/TTL transcurrida | [ ] |
| Evidencia de auditoría | Salidas adjuntas al ticket | [ ] |

Registro de retirada:

| Campo | Valor |
|-------|-------|
| Versión antigua retirada a las | `<hora>` |
| Tipo de retirada | `<deshabilitar / programar borrado / retirar de JWKS / archivar>` |
| Aprobada por | `<nombre>` |
| Excepciones aprobadas | `<ninguna o enlace>` |
| Próxima fecha de revisión | `<fecha>` |

## 8. Diferencias en una rotación de emergencia

Usa esta sección cuando la clave está comprometida o se sospecha exposición. No esperes
al calendario normal.

- [ ] Trata la clave antigua como hostil: detén de inmediato su uso para cifrar/firmar.
- [ ] Revoca o invalida tokens/sesiones dependientes cuando el material de clave podría generar pruebas válidas.
- [ ] Rota secretos derivados si la clave los protegía.
- [ ] Conserva logs forenses e historial de uso de clave antes de cambiar retención o borrado.
- [ ] Mantén acceso decrypt-only solo el tiempo necesario para la recuperación; documenta cada excepción.
- [ ] No reactives la clave comprometida por comodidad.
