# System Decommissioning Checklist — Companion Resources

Companion files for the [System Decommissioning Checklist Template](https://stackpractices.com/docs/system-decommissioning-checklist-template/) on StackPractices.com.

## What's included

| File | Description |
|---|---|
| `decommissioning-checklist.md` | Blank evidence-first checklist: owner, evidence link, reversibility, exit criterion, and status for every control |
| `decommissioning-checklist.es.md` | Spanish version of the same checklist |
| `example-filled.md` | Filled example for the synthetic `legacy-auth-service` scenario |
| `decommissioning-notification.txt` | Final shutdown execution notice with rollback owner, evidence ticket, observation window, and cadence |
| `decommissioning-notification.es.txt` | Spanish version of the final shutdown notice |
| `post-decommissioning-audit.md` | Evidence-first audit template for the post-shutdown billing/observation cycle |
| `post-decommissioning-audit.es.md` | Spanish version of the post-decommissioning audit template |
| `verify-remaining-resources.sh` | Convenience wrapper that runs the tested scanner against a normalized inventory export |
| `scan_decommission.py` | Residual-resource scanner for a normalized inventory JSON file |
| `analyze_access_log.py` | Access-log grouping helper that identifies consumers by `client_id` or a stable fingerprint |
| `fixtures/decommission-inventory.json` | Normalized inventory fixture with active residuals, review items, an approved retained archive, and clean checks |
| `fixtures/decommission-inventory-clean.json` | Remediated inventory fixture whose scan passes while keeping the approved evidence archive |
| `fixtures/access-log.jsonl` | JSONL access-log fixture with batch, Excel/BI, uptime-check, and unknown consumers |
| `scan-output.txt` | Deterministic failing output of the scanner against the inventory fixture |
| `scan-output-clean.txt` | Deterministic passing output of the scanner against the remediated inventory fixture |
| `access-log-analysis.txt` | Deterministic output of the access-log helper against the log fixture |
| `failure-cases.csv` | Four cited public incidents/case studies mapped to checklist controls |
| `generate_reversibility_svg.py` | Generator for the EN/ES reversibility diagrams used on the page |
| `generate_consumer_cadence_svg.py` | Generator for the EN/ES consumer-cadence timelines derived from the access-log fixture |
| `assets/reversibility-*.svg` | Generated reversibility diagrams, desktop and mobile variants |
| `assets/consumer-cadence-*.svg` | Generated consumer-cadence timelines, desktop, tablet, and mobile variants |
| `test_companion.py` | Stdlib `unittest` suite covering scanner logic, deterministic outputs, fixture grouping, citations, and templates |

## Quick start

```bash
python scan_decommission.py --service legacy-auth-service --inventory fixtures/decommission-inventory.json
python analyze_access_log.py fixtures/access-log.jsonl
python -m unittest -v test_companion.py
```

The scanner exits `1` when active residuals exist, `2` when nothing active remains but review items need a decision, `3` when `--service` contradicts the inventory's declared `service` field, and `0` when the inventory is clean. It also forces a review (`2`) when the service appears nowhere in the DNS or resource entries: zero active residuals is success, but zero total mentions usually means a typo or the wrong export. The main fixture intentionally exits `1`: it is a negative example showing what a failed closeout looks like. The remediated fixture exits `0` while keeping the approved evidence archive, showing that retention with an owner and expiry is not a failure.

## Inventory format

The scanner does not need cloud credentials. It consumes a normalized JSON export with two arrays:

- `dns`: records with `name`, resolver `status`, and `answers`.
- `resources`: objects with `type`, `id`, `state`, `service` or tags, `disposition` (`retire` or `retain`), and optional `detail`.

A top-level `service` field is optional but recommended. When present, it must match `--service` exactly; otherwise the scanner stops with exit `3` before classifying anything. Without that declared field, the scanner still guards the other false negative: if no DNS record or resource mentions the service at all, the report marks the scan as review instead of passing an inventory that never mentions the service.

That boundary is deliberate: inventory collection is account-specific and often already exists in a CMDB, cloud export, or platform inventory. The validated part here is the decision logic — especially the DNS rule that an empty answer or NXDOMAIN is clean only when the answer list is empty, not because a resolver command happened to exit zero.

## Reproducing the evidence

From this directory:

```bash
python scan_decommission.py --service legacy-auth-service --inventory fixtures/decommission-inventory.json > scan-output.txt
python scan_decommission.py --service legacy-auth-service --inventory fixtures/decommission-inventory-clean.json > scan-output-clean.txt
python analyze_access_log.py fixtures/access-log.jsonl > access-log-analysis.txt
python generate_reversibility_svg.py --out assets
python generate_consumer_cadence_svg.py --out assets
python -m unittest -v test_companion.py
```

The tests compare all CLI outputs exactly with the committed text files and regenerate the cadence SVGs byte-for-byte after newline normalization. If you intentionally change the logic or fixtures, regenerate the outputs in the same run and update the tests if the expected counts change.

## Limits

- The fixture is synthetic. It demonstrates the evidence shape; it is not a real AWS account or production log.
- The scanner validates a normalized inventory. It does not replace discovery in cloud accounts, Kubernetes, Terraform state, or logs.
- A passing scan means "nothing matching this service remains in this inventory", not "every dependency in the company is gone".
