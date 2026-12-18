# Ejemplo rellenado — Drill de rewrap envelope con SQLite

Este es el runbook rellenado para el laboratorio reproducible de este directorio. No es
una historia de producción. Su valor es que cada conteo lo produce `rotation_lab.py`
y puede regenerarse con `generate_drill_output.py`.

## 0. Cabecera de la rotación

| Campo | Valor |
|-------|-------|
| Nombre de la rotación | `sqlite-envelope-rewrap-drill-20261218` |
| Responsable del runbook | Operador del laboratorio |
| Responsable suplente | No necesario — base de datos local desechable |
| Canal de comunicación | `drill-output.txt` |
| Ventana de ejecución | Ensayo local, sin ventana de producción |
| Fecha límite de rollback | Antes de la retirada forzada de `key_v1` |
| Fecha límite de retirada de la clave antigua | Después de `count(key_v1)=0` y de pasar la muestra de decrypt |
| Ticket de cambio/incidente | Solo drill local |

## 1. Clasificación de la clave

| Campo | Valor |
|-------|-------|
| Identidad de la clave | `key_v1` → `key_v2` en un keyring local sintético |
| Propósito de la clave | envolver/desenvolver claves de cifrado de datos por registro |
| Algoritmo y tipo | AES-GCM, claves simétricas de laboratorio |
| Proveedor o almacén | keyring gestionado por la aplicación |
| Mecanismo de rotación | rewrap |
| ¿Requiere migración de datos? | solo rewrap; los ciphertexts de payload no se re-cifran |
| Versión activa para cifrar/firmar | `key_v1` antes de la rotación, `key_v2` después |
| Versiones permitidas para descifrar/verificar | `key_v1` y `key_v2` durante el solapamiento |
| Consumidores | verificador SQLite local |
| Dependencia de backup/restore | ninguna — base de datos desechable |

## 3. Resultado previo

- [x] Mecanismo identificado como rewrap.
- [x] La base de datos contiene metadata de versión por fila.
- [x] La migración confirma cada lote de forma atómica.
- [x] La reanudación vuelve a consultar las filas marcadas como `key_v1`.
- [x] La retirada se bloquea mientras quedan ciphertexts antiguos.
- [x] La retirada forzada existe solo para demostrar el modo de fallo.

## 4B. Evidencia de ejecución

Estado inicial:

```text
initialized records=1000 active_version=key_v1
```

La primera migración se interrumpió intencionalmente después de 400 intentos de actualización
de filas. El borde del lote importó: 250 filas ya estaban confirmadas, mientras que 150
actualizaciones del segundo lote se revirtieron.

```text
interrupted during batch; committed rows=250 rolled_back=150
```

Estado observado antes de reanudar:

```text
key_v1 750
key_v2 250
```

La retirada se rechazó correctamente en ese punto:

```text
BLOCKED key_v1 still protects 750 rows; retirement refused
```

La reanudación migró solo las filas que seguían cifradas con la versión antigua:

```text
committed rows=750 batches=3 remaining_key_v1=0
```

Verificación antes de la retirada:

```text
PASS decrypted 5/5 sampled rows
```

Retirada después de pasar los gates:

```text
retired key_v1; remaining ciphertexts=0
```

## 6. Demostración del fallo

Una segunda base de datos del laboratorio se interrumpió con 6 filas todavía protegidas
por `key_v1` y 4 filas ya migradas a `key_v2`. Forzar la retirada hizo el fallo medible:

```text
retired key_v1; remaining ciphertexts=6
FAIL decrypted 4/6 sampled rows
```

Las 4 filas correctas eran las ya migradas a `key_v2`; las 2 filas de la muestra que
permanecían sin migrar con `key_v1` no pudieron descifrarse. Ese es exactamente el fallo
que el gate de retirada existe para evitar.

## 7. Decisión de retirada

| Gate | Evidencia | Pasa |
|------|-----------|------|
| Conteo por versión de clave | `remaining_key_v1=0` | [x] |
| Muestra de decrypt | `PASS decrypted 5/5 sampled rows` | [x] |
| Nuevas escrituras | No aplica — datos estáticos del drill | [x] |
| Salud de consumidores | Verificador local correcto | [x] |
| Backups/datos inmutables | No aplica — laboratorio desechable | [x] |
| Evidencia de auditoría | `drill-output.txt` regenerado desde la ejecución real | [x] |

Decisión: la retirada es segura en el primer drill solo después de reanudar y verificar.
En el drill forzado, la retirada es el incidente que se está demostrando, no un modelo
para copiar.
