# Helm Chart Templating — Render Matrix Lab

Companion code for the StackPractices recipe
[Helm Chart Templating: Render and Debug Charts](https://stackpractices.com/recipes/kubernetes-helm-chart-templating/).

This repository is a small render laboratory, not just a sample chart. `my-chart/` is the copy-paste chart; `cases/` contains the broken inputs and template mutations; `scripts/run-render-matrix.py` renders every scenario and writes the raw stdout, stderr, exit codes, and diffs under `evidence/`. No Kubernetes cluster is required.

## Layout

| Path | What it contains |
|------|------------------|
| `my-chart/Chart.yaml` | Chart metadata. The local `cache` dependency is declared without a repository because the subchart is vendored unpacked |
| `my-chart/values.yaml` | Defaults for replicas, image, service, resources, ingress, config values, cache, and a global domain |
| `my-chart/values.schema.json` | JSON Schema validation for required keys, types, enums, and port ranges |
| `my-chart/values/staging.yaml` | Staging overrides |
| `my-chart/values/production.yaml` | Production overrides |
| `my-chart/templates/` | Deployment, Service, ConfigMap, Ingress, and helpers used by the matrix |
| `my-chart/charts/cache/` | Tiny vendored subchart used to test parent values, subchart scope, and globals |
| `cases/values/` | Values files for type coercion, schema failures, null deletion, multi-document values, and subchart overrides |
| `cases/templates/` | Mutated templates for whitespace, unquoted output, scope loss, and helper-name collisions |
| `scripts/run-render-matrix.py` | Reproducible runner; copies the chart into a temporary directory for each scenario |
| `scripts/build-evidence-graphics.py` | Generates the bilingual SVG comparison of the multi-document values result from the recorded stdout |
| `scripts/build-evidence-index.py` | Regenerates `evidence/README.md` from the matrix CSV and checks that every linked artifact exists |
| `evidence/` | Captured output from the recorded run |

The `cache` subchart is intentionally vendored as readable files. Do not run `helm dependency update` for this lab; dependency management and publishing are outside the scope of the recipe.

## Run the matrix

Install or download Helm, then pass one or two binaries to the runner:

```bash
# One binary
python scripts/run-render-matrix.py --helm /path/to/helm

# Helm 3 and Helm 4 side by side
python scripts/run-render-matrix.py \
  --helm3 /path/to/helm-3.22.2 \
  --helm4 /path/to/helm-4.3.3
```

On Windows, pass the full path to `helm.exe`. The runner exits non-zero if any scenario returns an unexpected exit code.

## Scenarios

| Scenario | What it demonstrates |
|----------|----------------------|
| `valid-default` | The chart renders with its defaults |
| `valid-production` | The production override renders the expected replicas, image, host, and global domain |
| `precedence-order` | Staging then production makes production win; `--set` wins last |
| `precedence-reverse` | Reversing the same two files makes staging win |
| `merge-null-array` | `null` deletes a default key and arrays are replaced rather than merged |
| `multidoc-values` | Helm 3 reads only the first YAML document in a values file; Helm 4 merges the documents |
| `subchart-global` | Parent values are scoped into the subchart and `global` values remain visible there |
| `optional-default` | A deleted optional `LOG_LEVEL` falls back to the template default |
| `missing-no-guard` | Without `default` or `required`, the missing value renders as an empty YAML scalar |
| `unquoted-types` | Without `quote`, `off` renders as `false` and `2.0` renders as `2` |
| `bad-whitespace` | Bad indentation fails as a YAML parse error before anything reaches a cluster |
| `indent-vs-nindent` | Replacing `nindent` with `indent` drops the leading newline and makes the Deployment invalid YAML |
| `schema-wrong-type` | `values.schema.json` rejects a string passed as `service.port` |
| `schema-invalid-enum` | `values.schema.json` rejects a `LOG_LEVEL` outside the allowed enum |
| `schema-missing-required` | The schema rejects a required key deleted with `null` before template execution |
| `template-missing-required` | Without the schema, `required` fails during template execution |
| `scope-dot-in-range` | Using `.` instead of `$` inside `range` loses access to the root scope |
| `helper-collision` | A duplicate named template wins globally in both parent and subchart output |

## Evidence

- `evidence/README.md` — clickable index of stdout, stderr, and diff files for every scenario.
- `evidence/render-matrix.csv` — one row per scenario and Helm version, with command, exit code, file names, hashes, and error excerpt.
- `evidence/*-stdout.txt` and `*-stderr.txt` — raw output for each run.
- `evidence/diff-*-helm3-helm4.txt` — stdout diffs between Helm 3.22.2 and Helm 4.3.3.
- `evidence/lint-helm3.txt` and `lint-helm4.txt` — lint output; both pass with only the optional chart-icon notice.
- `evidence/environment.txt` — date, platform, Python version, and exact Helm versions.
- `evidence/helm-multidoc-values-render-diff*.svg` — bilingual desktop/mobile visualization of the one semantic stdout difference, generated from the recorded Helm 3/4 output.

After rerunning the matrix, regenerate the derived evidence artifacts with:

```bash
python scripts/build-evidence-index.py
python scripts/build-evidence-graphics.py
```

`stdout_sha256` is the raw output hash. `normalized_sha256` removes blank lines before hashing because Helm 4 emits extra blank lines between rendered documents; it is a smoke comparison for the rendered documents, not a canonical YAML parser.
