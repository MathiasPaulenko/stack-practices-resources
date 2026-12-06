# Deployment Checklist Template — Companion Resources

Downloadable files for the [Deployment Checklist Template](https://stackpractices.com/docs/deployment-checklist-template/) on StackPractices.

## Files

| File | What it is |
|------|------------|
| `deployment-checklist-template.md` / `.es.md` | Evidence-first deployment release record. Copy it into your repo or wiki and fill it once per release. |
| `example-filled.md` / `.es.md` | The same record filled for `api-billing v2.4.0`, with migration timing, baseline metrics, rollback trigger, and sign-off. URLs use `.invalid` because this is a worked example. |
| `release-record.yaml` | Blank machine-readable record with placeholders and validator hints. The validator rejects it until the placeholders are replaced. |
| `release-record.good.yaml` | Machine-readable version of the filled example. It passes the validator. |
| `release-record.bad.yaml` | Incomplete record used to test failure output. It is intentionally invalid. |
| `release-record.schema.json` | JSON Schema describing the machine-readable release record. |
| `validate-release-record.py` | Small validator that fails when critical release evidence is missing. Requires Python and PyYAML. |
| `incidents.yaml` | Public deployment incidents mapped to the checklist controls they expose. The Knight Capital entry includes SEC-sourced timeline facts used by the incident visual. |
| `canary-deploy.sh` | Legacy optional example for Kubernetes + Istio. Keep it only if it matches your platform; it is not the core artifact. |
| `deployment-communication.txt` | Minimal handoff note. For complete stakeholder communication, use the dedicated rollout communication template. |

## Usage

1. Copy `deployment-checklist-template.md` into your repo or wiki.
2. Fill the release identity, risk tier, owners, metrics, rollback trigger, and evidence links before deployment.
3. Copy `release-record.yaml` and fill it with the same facts; use `release-record.good.yaml` as the complete reference.
4. Run the validator against the filled copy before closing the release:

```bash
python validate-release-record.py release-record.yaml
```

Expected result:

```text
PASS release-record.yaml
required evidence present: 18/18
```

The validator also prints `migration evidence present: 3/3` when `migration.applies` is true. A failing run prints the missing evidence one line at a time. Test it with `release-record.bad.yaml` if you want to see the failure contract.
