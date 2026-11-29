# Voucher Pattern

Runnable companion for the StackPractices pattern
[Voucher Pattern](https://stackpractices.com/patterns/voucher-pattern/).

Signed, short-lived tokens that prove a claim between services without exposing
credentials. Each demo issues a voucher, verifies a valid one, and shows a
tampered token being rejected.

## Files

| File | What it does |
|---|---|
| `voucher_pattern.py` | `hmac`/`hashlib` voucher issue + verify with expiry check. |
| `voucher_pattern.mjs` | `node:crypto` HMAC-SHA256 version with `timingSafeEqual`. |
| `src/main/java/VoucherPattern.java` | JCA `Mac` version; serializes claims to real JSON and checks `expiresAt` after the signature. |

## Run

```bash
python voucher_pattern.py     # no deps
node voucher_pattern.mjs      # Node 18+, no deps
javac src/main/java/VoucherPattern.java -d out && java -cp out VoucherPattern   # JDK 16+
```

Expected: `Report delivered to user-123` (or `Valid: true`) followed by a
rejection for the tampered token.

In real systems, keep the shared secret in a secret manager, scope vouchers to
an audience, and prefer RS256/ES256 when the verifier must not hold the signing
key.
