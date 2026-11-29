# Zero Trust Architecture — Companion Files

Runnable examples from the [Zero Trust Architecture guide](https://stackpractices.com/guides/zero-trust-architecture-guide/): continuous access evaluation, SPIFFE/SPIRE-style mutual TLS identity, and an OPA policy written in Rego.

## Files

- `access_policy.rego` — deny-by-default authorization policy for OPA: admin reads in production, team-scoped updates gated by device trust score.
- `risk_evaluator.py` — continuous access evaluation that scores request context and returns `allow`, `step-up`, or `deny`.
- `spiffe_mtls.py` — simulation of SPIFFE/SPIRE mutual authentication: workloads present SVIDs and verify them against a shared trust bundle.

## Run

```bash
python risk_evaluator.py   # prints allow / step-up / deny for sample contexts
python spiffe_mtls.py      # prints True for a trusted pair, False for a rogue service
```

`access_policy.rego` can be evaluated with the [OPA CLI](https://www.openpolicyagent.org/docs/latest/cli/):

```bash
opa eval -d access_policy.rego -i input.json 'data.zerotrust.access.allow'
```

No third-party Python dependencies — Python 3.10+ is enough.
