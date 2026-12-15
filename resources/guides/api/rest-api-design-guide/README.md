# REST API Design Guide — Companion Resources

Runnable FastAPI artifacts behind the
[REST API Design Guide](https://stackpractices.com/guides/rest-api-design-guide/).

The integrated harness is `contract_app.py`: a small Orders/Users API whose
wire behavior is exercised by tests and exported to `results/wire-contract.json`.
The older single-topic files are still useful when you want one convention in
isolation, but the contract app is the canonical example.

## Files

| File | What it demonstrates |
|---|---|
| `contract_app.py` | Integrated mini API: error envelope, idempotency, ETag reads/writes, cursor pagination, rate-limit headers, deprecation headers, request IDs |
| `verify_wire_contract.py` | Runs the real app with a deterministic clock and writes the verified transcript |
| `results/wire-contract.json` | Eighteen verified request/response scenarios used by the guide |
| `test_wire_contract.py` | Regression tests for the contract behavior |
| `openapi_snippet.yaml` | OpenAPI spec fragment matching the integrated contract |
| `verify_openapi_alignment.py` | Checks that the spec documents the statuses and headers observed in the transcript |
| `results/openapi-alignment.json` | Fourteen passing spec/transcript alignment checks |
| `render_rate_limit_evidence.py` | Generates the rate-limit timeline SVGs from the verified transcript |
| `results/assets/` | Generated SVG evidence assets copied into the site |
| `error_envelope.py` | One consistent error shape (`code`, `message`, `field`, `documentation_url`, `trace_id`) in isolation |
| `idempotency.py` | Focused `Idempotency-Key` example on `POST /v1/orders` |
| `etag_conditional.py` | Focused `ETag` + `If-None-Match` example |
| `rate_limit_headers.py` | Focused `X-RateLimit-*` and `429` + `Retry-After` example |
| `deprecation.py` | Focused `Deprecation`, `Sunset` and `Link` example |
| `cursor_pagination.py` | Focused cursor pagination example |
| `request_id.py` | Focused `X-Request-ID` middleware example |

## Verify the contract

```bash
pip install -r requirements.txt
python -m pytest -q test_wire_contract.py
python verify_wire_contract.py
python verify_openapi_alignment.py
python render_rate_limit_evidence.py
```

Tested with Python 3.15 and the pinned versions in `requirements.txt`.

The verification script is deterministic: repeated runs produce the same
`results/wire-contract.json` byte-for-byte. It covers:

- `422` validation errors with one error envelope and a propagated request ID
- `201 + Location + ETag` on order creation
- idempotent replay with the same status, body, `Location`, and `ETag`
- replay when the same JSON body arrives with keys in a different order
- `409` when the same idempotency key carries a different body
- `304` on a conditional read, with the validator still present
- a successful `If-Match` write rotating the `ETag`, followed by `412` on the older write
- a post-rejection read proving the newer state survived
- cursor pagination continuing at `usr_003` after `usr_002`
- `429 + Retry-After` after two requests in the deterministic demo window
- `200` again after the documented reset boundary
- RFC 9745 `Deprecation` date syntax, `Sunset`, and successor `Link` headers

## Run it manually

```bash
uvicorn contract_app:app --port 8000

curl -i -X POST localhost:8000/v1/orders \
  -H "Idempotency-Key: 550e8400-e29b-41d4-a716-446655440000" \
  -H "Content-Type: application/json" \
  -d '{"customer_id":"usr_123","items":[{"sku":"PROD-001","quantity":2}]}'
```

Retry the same request with the same key and body. The service returns the
stored `201` response instead of creating a second order.
