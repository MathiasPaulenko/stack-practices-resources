# HMAC Request Signing — Companion Files

Runnable evidence for the recipe [HMAC Request Signing: Verified Examples + AWS SigV4](https://stackpractices.com/recipes/request-signing-hmac/).

The repository does three jobs:

1. Prove that one canonical HMAC contract produces the same bytes and signature in Python, JavaScript, Java and Go.
2. Check a dependency-free AWS SigV4 signer against the 34 known-answer vectors vendored in `aws4_testsuite/`.
3. Exercise replay ordering, key rotation, and a real mitmproxy byte-mutation lab so the operational claims have runnable evidence.

## Quick start

```bash
python generate_vectors.py   # only needed after changing vector inputs
python run_conformance.py
python run_operational_evidence.py

# optional byte-mutation lab, requires mitmproxy on PATH
python run_proxy_lab.py
```

Expected output:

```text
hmac 20/20 language checks, 5/5 interop vectors, 2/2 positive controls, 9/9 negative scenarios, 20/20 edge cases; sigv4 34/34 vectors
```

Python and Node run locally. If `javac` or `go` are not installed, the harness uses the local Docker images `eclipse-temurin:21-jdk` and `golang:1.25-alpine` with this directory mounted at `/work`.

## Canonical HMAC contract

```text
METHOD
PATH
CANONICAL_QUERY
TIMESTAMP
SHA256_HEX(RAW_BODY)
```

- `CANONICAL_QUERY` percent-decodes each key/value once, RFC 3986-encodes it again with uppercase hex, sorts after encoding and joins pairs as `key=value`.
- `TIMESTAMP` is RFC 3339 UTC with whole seconds.
- The signature is lowercase hex HMAC-SHA256 in every language.
- `+` is a literal plus, not a space. A space is `%20`. Malformed percent escapes and invalid UTF-8 are rejected by the verifier.

The pinned inputs live in `golden-vectors.json`; the language-neutral runner input is `cases.tsv`. Do not edit either one manually. Change `generate_vectors.py`, regenerate both, and review the signature diff.

The permanent cross-language edge matrix lives in `edge-cases.tsv`; unlike the generated golden vectors, those rows are curated regression cases with fixed clocks.

## Main files

| File | Role |
| --- | --- |
| `hmac_core.py` | Python signing and verification core shown verbatim in the recipe |
| `hmac-core.js` | JavaScript signing and verification core shown verbatim in the recipe |
| `HmacSigner.java` | Java signing and verification core shown verbatim in the recipe |
| `sign-request.go` | Go implementation and conformance CLI |
| `sign_request.py` | Python conformance CLI around `hmac_core.py` |
| `sign-request.js` | JavaScript conformance CLI around `hmac-core.js` |
| `RequestSigner.java` | Java conformance CLI; inherits the tested core from `HmacSigner` |
| `example_usage.py` | Executable copy of the Python round-trip snippet shown in the recipe |
| `edge-cases.tsv` | Curated cross-language verifier edge cases |
| `run_conformance.py` | Cross-language harness, negative tests and SigV4 suite runner |
| `run_operational_evidence.py` | Deterministic replay-ordering and key-rotation evidence runner |
| `run_proxy_lab.py` | Orchestrates the local verifier plus mitmproxy byte-mutation lab |
| `proxy_lab_server.py` | Minimal HMAC-verifying HTTP server used by the proxy lab |
| `proxy_lab_addon.py` | mitmproxy addon that mutates signed bytes and records upstream outcomes |
| `aws-sigv4.py` | Dependency-free AWS Signature v4 signer and vendored-suite runner |
| `results/` | Stable JSON results and generated SVG evidence panels |
| `webhook-verify.js` | Express + Redis nonce verifier; signature is checked before consuming the nonce, and direct execution runs a dependency-free demo |
| `webhook-stripe-verify.js` | Stripe-style `t=...,v1=...` verifier demo |
| `nonce-cache.py` | Bounded in-memory nonce cache for single-process services |
| `key-rotation.py` | Overlap-window rotation using the canonical contract |
| `key-rotator.py` | Version-tagged rotation using the canonical contract |

## AWS SigV4 suite

`aws4_testsuite/` is vendored from botocore's `tests/unit/auth/aws4_testsuite`, which preserves the AWS Signature Version 4 test suite. The original Apache-2.0 license and notice files are included in that directory.

Run it directly:

```bash
python aws-sigv4.py --test-suite
```

The runner compares canonical request, string to sign and authorization header independently. It documents one fixture repair: `get-vanilla-with-session-token` omits `X-Amz-Security-Token` from `.req`, while the expected `.creq/.sts/.authz` sign it. The runner restores the header from `.sreq` and records that fact in `results/sigv4-results.json`.

## Evidence assets

Refresh the JSON results first, then generate the SVG panels:

```bash
python run_operational_evidence.py
python run_proxy_lab.py   # optional; requires mitmproxy
python generate_visuals.py
```

Outputs are written to `results/` and copied manually into the web repository when the recipe changes. The JSON files intentionally contain no volatile timestamps; a clean rerun should not dirty the tree when nothing semantic changed. `run_proxy_lab.py` is optional for readers because it needs `mitmproxy`; its checked-in output is `results/proxy-lab.json`.
