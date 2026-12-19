# Technical Documentation Strategy — Companion

Reproducible evidence and tooling for the [Technical Documentation Strategy guide](https://stackpractices.com/guides/technical-documentation-strategy-guide/) on StackPractices.

This companion is not a template pack. It contains a local documentation-drift audit, a pull-request guard, a deterministic fixture, a copyable CI control plane, and the public-repository dataset behind the guide's charts.

## Layout

| Path | What it contains |
|---|---|
| `docs_drift_audit.py` | Local git audit: code/docs co-change, ownership resolution, file age, and stale inventory. Stdlib-only Python. |
| `docs_pr_guard.py` | Pull-request check that fails when source files change without a non-release documentation file. |
| `examples/control-plane/` | Copyable `CODEOWNERS`, GitHub Actions workflow, and toolkit layout for a service repository. |
| `scripts/build_fixture_repo.py` | Builds the deterministic fixture repository used in the guide. |
| `scripts/collect_public_docs_drift.py` | Recreates the public GitHub dataset through the REST API. |
| `scripts/render_docs_drift_charts.py` | Renders the bilingual desktop and mobile SVG charts from the CSV data. |
| `data/` | Repository manifest, summary CSV, PR rows, inventory sample, collection debug data, and methodology. |
| `evidence/fixture-audit-output.txt` | Stable text output produced by running the audit on the fixture. |
| `results/` | Generated SVG evidence used by the guide. |
| `tests/` | Pytest suite for the audit, guard, fixture, dataset helpers, chart renderer, and control-plane sync. |

The old `readme-template.md`, `adr-template.md`, and `runbook-template.md` files are now pointers to the maintained artifact-level resources on the site. They remain only so older links to this folder do not lead to misleading duplicate templates. `codeowners-example` and `stale-docs-check.sh` are also superseded by the control-plane example and the audit CLI; they remain as legacy compatibility files, not as the recommended path.

## Audit a repository

Requirements: Python 3.10+ and git. The tools use only the Python standard library.

```bash
python docs_drift_audit.py --repo /path/to/service --since-days 180 --stale-days 180
```

For machine-readable output:

```bash
python docs_drift_audit.py --repo /path/to/service --format json --output docs-drift-report.json
```

For a pull-request check, run the guard against the merge base:

```bash
python docs_pr_guard.py --repo /path/to/service --base origin/main
```

The guard is deliberately strict. It does not know whether a code change affects behavior, operations, or public interfaces, and it does not accept release-note-only edits as maintenance of narrative or reference documentation. Treat the first rollout as a measurement signal, agree on when the `docs-not-needed` bypass is legitimate, and only then make the check required.

## Reproduce the fixture result

```bash
python scripts/build_fixture_repo.py --output scratch/fixture-repo
python docs_drift_audit.py \
  --repo scratch/fixture-repo \
  --since-days 120 \
  --stale-days 180 \
  --as-of 2025-10-01T00:00:00Z
```

Expected output:

```text
Docs drift audit: scratch/fixture-repo
As of: 2025-10-01T00:00:00Z
Window: last 120 days; stale threshold: 180 days

Code/docs co-change
  commits analyzed: 4
  code commits: 3
  code+docs commits: 2 (66.7%)
  code+non-release docs commits: 1 (33.3%)

Documentation inventory
  files: 3
  release-note files excluded: 1
  owned: 2 (66.7%)
  stale: 1 (33.3%)

Needs attention
  README.md - stale 264d
  docs/guide.md - 61d, unowned
```

The fixture is synthetic and deterministic. It demonstrates what the measurements mean; it is not evidence about a real company.

## Copy the control-plane example

`examples/control-plane/` contains the minimum enforceable setup:

```text
.github/CODEOWNERS
.github/workflows/docs-control.yml
.markdownlint-cli2.jsonc
tools/docs/docs_drift_audit.py
tools/docs/docs_pr_guard.py
```

Copy those paths into a service repository, replace the placeholder team handles, and create a `docs-not-needed` label. The markdownlint config disables line length, inline HTML, and first-line-H1 rules because they create avoidable noise in imported documentation; tighten it if your team already has a stricter house style. The workflow does four things:

1. fails a pull request that changes source files without documentation unless the bypass label is present;
2. writes a docs-drift summary to the GitHub Actions job summary;
3. lints Markdown structure with markdownlint-cli2 `0.24.2`;
4. checks Markdown links with markdown-link-check `3.15.0` and runs Vale `3.29.0` when the repository already has `.vale.ini`.

Do not make every lane blocking on day one. Measure the baseline first, then enforce the lanes whose false-positive rate the team can operate.

### Live execution evidence

The control plane was executed in [docs-control-plane-demo](https://github.com/MathiasPaulenko/docs-control-plane-demo), a public demo service repository whose control files are byte-identical copies of the example. Its pull request history demonstrates the three designed states:

- [PR #1](https://github.com/MathiasPaulenko/docs-control-plane-demo/pull/1) changed source without documentation — the guard failed (`evidence/ci-guard-failure-pr1.txt` is the exact job output);
- [PR #2](https://github.com/MathiasPaulenko/docs-control-plane-demo/pull/2) failed the same way, then the `docs-not-needed` label re-triggered the workflow and the guard step was skipped while the drift measurement still ran;
- [PR #3](https://github.com/MathiasPaulenko/docs-control-plane-demo/pull/3) changed source and runbook together — the guard passed and the measurement step wrote `evidence/ci-drift-report-pr3.txt` to the job summary.

GitHub expires run logs after 90 days. `evidence/ci-run-metadata.json` maps every captured output to its run id and URL, and the full-page captures of the two key job views are versioned next to the text excerpts.

## Public dataset

The measured snapshot is from 2026-12-19. For each repository the collector inspected the default branch through the GitHub REST API, sampled up to 35 meaningful merged code PRs from a 60-candidate window sorted by immutable creation time within the previous 90 days, and sampled up to 30 maintained documentation files evenly across the sorted in-repo inventory after excluding detected release notes.

| Repository | Archetype | Docs files | Raw docs co-change | Non-release docs co-change | Docs unchanged 180+ days | Owned docs |
|---|---|---:|---:|---:|---:|---:|
| backstage/backstage | in-tree platform monorepo | 805 | 30.0% (6/20) | 30.0% (6/20) | 46.7% | 100.0% |
| django/django | in-tree framework documentation | 282 | 34.3% (12/35) | 5.7% (2/35) | 46.7% | 0.0% |
| fastapi/fastapi | in-tree multilingual documentation | 1,707 | 80.0% (12/15) | 26.7% (4/15) | 10.0% | 0.0% |
| grafana/grafana | in-tree product monorepo | 948 | 2.9% (1/35) | 2.9% (1/35) | 23.3% | 99.2% |
| hashicorp/terraform | limited in-tree documentation | 25 | 0.0% (0/35) | 0.0% (0/35) | 100.0% | 100.0% |
| kubernetes/kubernetes | split documentation | 149 | 0.0% (0/35) | 0.0% (0/35) | 86.7% | 100.0% |
| react/react | split documentation | 125 | 2.9% (1/35) | 2.9% (1/35) | 80.0% | 0.0% |
| microsoft/vscode | split documentation | 72 | 0.0% (0/35) | 0.0% (0/35) | 50.0% | 0.0% |

Read this as a comparison of repository shapes, not a league table of documentation quality. Split-documentation projects keep most user documentation elsewhere, so a low in-repo co-change rate is expected. The release-note split also matters: FastAPI falls from 80.0% raw co-change to 26.7% outside release notes, and Django from 34.3% to 5.7%. Even the non-release rate cannot prove that the right document was updated, and many code changes legitimately need no documentation. The full method and caveats are in `data/docs-drift-methodology.json`.

## Regenerate the dataset and charts

The collector needs either `GITHUB_TOKEN` or an authenticated GitHub CLI:

```bash
python scripts/collect_public_docs_drift.py --as-of 2026-12-19T03:47:48Z
python scripts/render_docs_drift_charts.py
```

Omit `--as-of` for a new measurement. Reusing the original timestamp preserves the window and age arithmetic, but it cannot recreate the exact repository trees because default branches keep moving; the committed CSVs are the frozen snapshot. The methodology file keeps the measurement date, window, sampling rules, and caveats; the chart renderer reads that date instead of hard-coding it.

## Run the tests

```bash
python -m pytest -q tests
```

The suite verifies the audit metrics, the pull-request guard, fixture reconstruction, dataset sampling helpers, SVG generation, and byte-level synchronization between the canonical toolkit and the copyable control-plane example.

Source guide: https://stackpractices.com/guides/technical-documentation-strategy-guide/
