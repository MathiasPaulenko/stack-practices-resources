# Patrón Voucher

Companion ejecutable del patrón de StackPractices
[Patrón Voucher](https://stackpractices.com/es/patterns/voucher-pattern/).

Tokens firmados y de corta duración que prueban una afirmación entre servicios
sin exponer credenciales. Cada demo emite un voucher, verifica uno válido y
muestra un token manipulado siendo rechazado.

## Archivos

| Archivo | Qué hace |
|---|---|
| `voucher_pattern.py` | Emisión y verificación de vouchers con `hmac`/`hashlib` y chequeo de expiración. |
| `voucher_pattern.mjs` | Versión HMAC-SHA256 con `node:crypto` y `timingSafeEqual`. |
| `src/main/java/VoucherPattern.java` | Versión con `Mac` de JCA; serializa las afirmaciones a JSON real y comprueba `expiresAt` tras la firma. |

## Ejecutar

```bash
python voucher_pattern.py     # sin dependencias
node voucher_pattern.mjs      # Node 18+, sin dependencias
javac src/main/java/VoucherPattern.java -d out && java -cp out VoucherPattern   # JDK 16+
```

Esperado: `Report delivered to user-123` (o `Valid: true`) seguido del rechazo
del token manipulado.

En sistemas reales, guarda el secreto compartido en un gestor de secretos,
acota los vouchers a una audiencia y prefiere RS256/ES256 cuando el verificador
no debe tener la clave de firma.
