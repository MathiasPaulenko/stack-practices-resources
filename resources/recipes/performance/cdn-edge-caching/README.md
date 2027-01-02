# CDN Edge Caching — Companion Files

Runnable evidence for the recipe [CDN Edge Caching: Cloudflare, CloudFront, Fastly](https://stackpractices.com/recipes/cdn-edge-caching/).

The companion has three jobs:

1. provide copyable provider configurations;
2. prove that the risky parts behave as intended;
3. reproduce the cache-key measurements and charts used by the article.

## Files

- `cloudflare-rules.json` — two ordered Cloudflare cache rules: immutable static assets first, private/auth bypass second.
- `cloudflare_cache_rules.py` — idempotent Rulesets API client. It reads the phase entrypoint and creates or patches only rules with the two StackPractices refs. It never uses the whole-ruleset `PUT` replacement operation.
- `mock_cloudflare.py` — recorded API fixture used by tests and generated evidence.
- `cloudfront.tf` — Terraform configuration for a private S3 bucket behind CloudFront OAC, with separate cache behaviors for HTML and `/assets/*`.
- `fastly.vcl` — complete VCL artifact with a placeholder backend, safe bypass rules, immutable static caching, fallback TTL, and a bounded `static` surrogate key.
- `fastly.test.vcl` — falco unit tests for the VCL behavior.
- `purge.sh` — minimal purge helper for CloudFront paths, Cloudflare URLs, and Fastly surrogate keys. `FASTLY_SOFT_PURGE=1` uses soft purge.
- `cache_key_lab.py` — deterministic cache-key fragmentation simulation.
- `edge_simulator.py` — local two-server toy edge that produces a real HTTP transcript for hit, query normalization, auth bypass, and versioned-file behavior.
- `make_charts.py` — generates localized desktop/mobile SVGs from the measured JSON datasets.
- `validate_provider_artifacts.py` — validates Terraform and Fastly VCL in pinned Docker images.
- `tests/` — regression tests for the Cloudflare workflow, cache-key model, edge probe, and charts.
- `pytest.ini` — keeps pytest warning output deterministic across environments.
- `outputs/` — canonical generated evidence; `outputs/charts/` contains the page-ready SVGs.
- `run_all.py` — regenerates all evidence and runs all checks.

## Run it

Python-only evidence:

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt  # Windows
# .venv/bin/python -m pip install -r requirements.txt    # Linux/macOS
.venv/Scripts/python run_all.py --no-docker              # Windows
# .venv/bin/python run_all.py --no-docker                # Linux/macOS
```

Full validation requires Docker Desktop or a Linux Docker daemon:

```bash
python run_all.py
```

Expected final line:

```text
all steps passed
```

The test count is currently `22 passed`; the stable completion contract is `all steps passed`.

## Canonical verification

Measured on 2027-01-02 with Python 3.15.2 on Windows, using:

- pytest 8.3.5
- matplotlib 3.11.2
- Terraform 1.17.3 (`hashicorp/terraform:1.17.3`)
- Terraform AWS provider 6.75.0, pinned in `cloudfront.tf`
- falco 2.3.0
- ShellCheck 0.12.0

`outputs/validation.txt` records the exact validation transcript:

- Terraform: `Success! The configuration is valid.` No cloud resources are created.
- Fastly lint: 0 errors, 0 warnings.
- Fastly tests: 9 passed, 15 assertions.

`outputs/cloudflare-fixture-diff.json` records the Cloudflare fixture before and after the apply run. Starting from a ruleset containing `customer_existing_cache_rule`, the client issues one `GET` followed by rule-level `POST` operations for the two missing refs. The final fixture state still contains the customer rule, no whole-ruleset `PUT` is issued, and the preexisting rule is not sent back in a replacement payload.

`outputs/cloudflare-reorder-fixture.json` and `outputs/cloudflare-reorder-transcript.txt` record the ordering regression separately. They start with the bypass rule before the static-assets rule and end with `static → bypass` after one rule-level `PATCH` using `position.after`; no `PUT` or `DELETE` is issued.

## Cache-key measurement

`cache_key_lab.py` uses a fixed seed (`20270102`), 50,000 requests, and 240 versioned assets. It is an analytical model of cache-key policies, not a claim about hidden vendor internals. Canonical results:

| Policy | Cache entries | Hit ratio |
| --- | ---: | ---: |
| raw query + cookie | 20,890 | 58.2% |
| raw query | 10,293 | 79.4% |
| sorted query | 10,131 | 79.7% |
| tracking stripped | 475 | 99.1% |
| all query ignored, versioned filenames | 240 | 99.5% |

`outputs/cache-key-progression.json` and `outputs/cache-key-progression.csv` checkpoint the same workload every 1,000 requests. They show cumulative first-seen cache keys over the replay, which is the dataset behind the progression SVGs.

The toy edge in `edge_simulator.py` deliberately uses a path-only key because the probe filenames carry immutable versions. Its transcript is in `outputs/probe-transcript.txt`.

## Provider caveats

- Cloudflare: use a token with the permissions Cloudflare currently documents for cache-rule management: Zone > Cache Rules > Edit, Account Rulesets > Edit, and Account Filter Lists > Edit. Restrict its account and zone resources as narrowly as the token UI allows. Run `cloudflare_cache_rules.py` once without `--apply`, review the JSON plan, then rerun with `--apply`.
- Cloudflare: the static rule ignores all query strings. Use it only when asset filenames carry content hashes or immutable versions.
- CloudFront: `bucket_name` must be globally unique. The example serves long-lived assets under `/assets/*` and short-lived HTML everywhere else.
- Fastly: replace the `origin.example.com` backend host with your origin or adapt the subroutines to your generated service VCL. Surrogate keys are case-sensitive and spaces separate keys.
