# Webhooks — Runnable Receivers

Companion to the StackPractices recipe [Webhooks](https://stackpractices.com/recipes/webhooks/).

Three drop-in webhook receivers with HMAC-SHA256 signature verification over the raw request body and an idempotency hook for duplicate event IDs.

## Files

| File | Purpose |
| --- | --- |
| `webhook_receiver_flask.py` | Flask receiver: `hmac.compare_digest` verification, `/webhooks` POST route, `is_duplicate` hook for Redis/DB dedupe |
| `webhook_receiver_express.js` | Express receiver: `express.raw` body + `crypto.timingSafeEqual`, same event-type switch |
| `WebhookController.java` | Spring Boot `@RestController`: `Mac` HMAC-SHA256 + `MessageDigest.isEqual` |

## Usage

1. Set `WEBHOOK_SECRET` to the secret the provider signs with (env var, not code, in production).
2. Point the provider's webhook URL at your public `/webhooks` endpoint.
3. For local testing, expose the receiver with `ngrok http 5000` (Flask), `ngrok http 3000` (Express), or Stripe CLI `listen --forward-to`.
4. Wire `is_duplicate`/`isDuplicate` to your dedupe store before going live — the stubs always return false.
