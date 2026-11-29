# XSS Prevention — Companion Code

Runnable versions of the examples from the
[Prevent Cross-Site Scripting (XSS)](https://stackpractices.com/recipes/xss-prevention/)
recipe on StackPractices.

## Files

| File | Description |
|------|-------------|
| `context_escapers.py` | Per-context output escapers: HTML body, attribute, JavaScript string (JSON), URL parameter — plus `safe_url()` protocol allowlisting that blocks `javascript:`/`data:` links |
| `sanitize.ts` | DOMPurify allowlist config with a `noopener noreferrer` link hook, plus a `marked` → sanitize pipeline for user-submitted markdown |
| `csp_nonce_flask.py` | Flask app emitting a strict `Content-Security-Policy` with a per-request nonce so inline scripts run only when they carry it |

## Requirements

- Python: stdlib only for the escapers; `pip install flask` for the CSP demo
- TypeScript: `npm install dompurify marked` and `ts-node`

## Notes

- Escape on output, not on storage — the context decides the escaping.
- Sanitizing is not escaping: use the allowlist pipeline for markup you
  intentionally keep, and context escapers everywhere else.
- CSP nonces make injected scripts inert; report-only mode first.
