# Webhooks — Receptores Ejecutables

Companion de la receta de StackPractices [Webhooks](https://stackpractices.com/es/recipes/webhooks/).

Tres receptores de webhook listos para usar con verificación de firma HMAC-SHA256 sobre el body crudo del request y un hook de idempotencia para event IDs duplicados.

## Archivos

| Archivo | Propósito |
| --- | --- |
| `webhook_receiver_flask.py` | Receptor Flask: verificación con `hmac.compare_digest`, ruta POST `/webhooks`, hook `is_duplicate` para dedupe con Redis/BD |
| `webhook_receiver_express.js` | Receptor Express: body crudo con `express.raw` + `crypto.timingSafeEqual`, mismo switch por tipo de evento |
| `WebhookController.java` | `@RestController` de Spring Boot: HMAC-SHA256 con `Mac` + `MessageDigest.isEqual` |

## Uso

1. Configura `WEBHOOK_SECRET` con el secreto con el que firma el proveedor (variable de entorno, no código, en producción).
2. Apunta la URL del webhook del proveedor a tu endpoint público `/webhooks`.
3. Para pruebas locales, expón el receptor con `ngrok http 5000` (Flask), `ngrok http 3000` (Express) o Stripe CLI `listen --forward-to`.
4. Conecta `is_duplicate`/`isDuplicate` a tu store de dedupe antes de salir a producción — los stubs siempre devuelven false.
