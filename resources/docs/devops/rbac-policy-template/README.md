# RBAC Policy Template — Companion Resources

Downloadable artifacts for the [RBAC Policy Template](https://stackpractices.com/docs/rbac-policy-template/) doc on StackPractices.

The useful unit here is not just the policy document. It is the loop: role matrix → policy → enforcement artifacts → validation output.

## Files

### Matrix and validation

| File | What it is |
|------|------------|
| `rbac-matrix.blank.csv` | Blank role matrix with the required column layout. Start here. Opens directly in Excel or Google Sheets. |
| `rbac-matrix.quickstart.csv` | The blank matrix with the first three rows filled in, so you can compare an empty row with a finished one before writing your own. |
| `rbac-matrix.example.csv` | Filled matrix for a fictional 40-person SaaS company. This is the good fixture. |
| `rbac-matrix.bad.csv` | Same matrix with intentional failures: missing approver, expired exception, missing service-account ownership, high admin concentration. |
| `rbac-matrix.schema.json` | JSON Schema describing the matrix fields. |
| `sod-conflicts.csv` | Separation-of-duties pairs used by the validator. |
| `actual-access.csv` | Toy actual-access export with deliberate drift findings. |
| `validate_rbac_matrix.py` | Python validator for matrix quality, expired exceptions, admin concentration, unexpected grants, unused assignments, and separation-of-duties conflicts. No third-party dependencies. |
| `validation-report.example.txt` | Captured output of the good matrix compared with the drifted access export. |
| `validation-report.bad.txt` | Captured output of the intentionally broken matrix. |

### Policy and evidence registers

| File | What it is |
|------|------------|
| `rbac-policy-template.md` | Standalone policy document template derived from the matrix. |
| `access-register.example.csv` | Example access register entries matching the fictional company. |
| `exception-register.example.csv` | Example exception register with compensating controls and expiry dates. |

### Enforcement artifacts

| File | What it is |
|------|------------|
| `kubernetes-rbac.yaml` | Test namespaces plus Kubernetes Roles, RoleBindings, ClusterRole, and ClusterRoleBinding derived from the matrix rows. |
| `aws-iam-boundary-policy.json` | AWS permissions boundary: maximum permissions for the operator role, not a grant by itself. |
| `aws-iam-operator-identity-policy.json` | Identity-based policy for the operator role. Effective access is the intersection with the boundary. |
| `aws-iam-role-trust-policy.json` | Example trust policy placeholder for creating the operator role. Replace the principal ARN before use. |
| `opa-prevent-privilege-escalation.yaml` | Complete Gatekeeper ConstraintTemplate plus constraint that blocks forbidden privileged role bindings. |
| `opa-rolebinding-validation.rego` | Standalone Rego source for the Gatekeeper rule. |
| `opa-test-input-denied.json` / `opa-test-input-allowed.json` | Admission-review-shaped inputs used to test the Rego rule locally. |
| `validation-report.opa.txt` | Captured `opa eval` output: denied contractor binding, empty violation set for the allowed security group. |
| `kubectl-verify-output.txt` | Transcript of the live kind-cluster verification (`kubectl apply` plus `auth can-i` checks), captured 2026-12-08. |
| `generate_evidence_svgs.py` | Generates the access-matrix heatmap and drift chart SVGs embedded in the article from the real CSVs, reusing the validator logic. Run with `python generate_evidence_svgs.py --output-dir out`. |

## Run the validator

```bash
python validate_rbac_matrix.py rbac-matrix.example.csv --actual actual-access.csv --today 2026-12-08
python validate_rbac_matrix.py rbac-matrix.bad.csv --today 2026-12-08
```

The first command exits nonzero because `actual-access.csv` intentionally contains drift. The second exits nonzero because `rbac-matrix.bad.csv` intentionally contains broken rows. Use `--today` when reproducing the captured reports; omit it to evaluate against the current date.

Test the OPA rule locally with an OPA binary or container:

```bash
opa eval -i opa-test-input-denied.json -d opa-rolebinding-validation.rego --format pretty 'data.k8srequiredrolebindings.violation'
opa eval -i opa-test-input-allowed.json -d opa-rolebinding-validation.rego --format pretty 'data.k8srequiredrolebindings.violation'
```

## How to use

1. Copy `rbac-matrix.blank.csv` as `rbac-matrix.csv` and fill one row per role/system/environment/access-level grant.
2. Define forbidden role pairs in `sod-conflicts.csv`.
3. Copy `rbac-policy-template.md` into your policy repository and replace the bracketed placeholders.
4. Adapt the Kubernetes and AWS artifacts so they implement rows from your matrix, not generic examples.
5. Export actual assignments from your IdP or platform into the `actual-access.csv` shape.
6. Run the validator before quarterly reviews and save the output with the attestation evidence.

## Related

- Doc: https://stackpractices.com/docs/rbac-policy-template/
- Recipe: https://stackpractices.com/recipes/implement-rbac/
- Doc (ES): https://stackpractices.com/es/docs/rbac-policy-template/
