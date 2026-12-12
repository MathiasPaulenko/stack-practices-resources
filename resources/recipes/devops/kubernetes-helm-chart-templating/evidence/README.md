# Render matrix evidence index

Generated from `render-matrix.csv` by `scripts/build-evidence-index.py`.

`out` is stdout and `err` is stderr. Empty files are intentional when Helm produced no output on that stream. The diff compares raw Helm 3 stdout with raw Helm 4 stdout; the normalized hashes in the CSV ignore blank lines.

| Scenario | Helm 3 | Helm 4 | Stdout diff |
|---|---|---|---|
| `valid-default` | [out](valid-default-helm3-stdout.txt) / [err](valid-default-helm3-stderr.txt) | [out](valid-default-helm4-stdout.txt) / [err](valid-default-helm4-stderr.txt) | [diff](diff-valid-default-helm3-helm4.txt) |
| `valid-production` | [out](valid-production-helm3-stdout.txt) / [err](valid-production-helm3-stderr.txt) | [out](valid-production-helm4-stdout.txt) / [err](valid-production-helm4-stderr.txt) | [diff](diff-valid-production-helm3-helm4.txt) |
| `precedence-order` | [out](precedence-order-helm3-stdout.txt) / [err](precedence-order-helm3-stderr.txt) | [out](precedence-order-helm4-stdout.txt) / [err](precedence-order-helm4-stderr.txt) | [diff](diff-precedence-order-helm3-helm4.txt) |
| `precedence-reverse` | [out](precedence-reverse-helm3-stdout.txt) / [err](precedence-reverse-helm3-stderr.txt) | [out](precedence-reverse-helm4-stdout.txt) / [err](precedence-reverse-helm4-stderr.txt) | [diff](diff-precedence-reverse-helm3-helm4.txt) |
| `merge-null-array` | [out](merge-null-array-helm3-stdout.txt) / [err](merge-null-array-helm3-stderr.txt) | [out](merge-null-array-helm4-stdout.txt) / [err](merge-null-array-helm4-stderr.txt) | [diff](diff-merge-null-array-helm3-helm4.txt) |
| `multidoc-values` | [out](multidoc-values-helm3-stdout.txt) / [err](multidoc-values-helm3-stderr.txt) | [out](multidoc-values-helm4-stdout.txt) / [err](multidoc-values-helm4-stderr.txt) | [diff](diff-multidoc-values-helm3-helm4.txt) |
| `subchart-global` | [out](subchart-global-helm3-stdout.txt) / [err](subchart-global-helm3-stderr.txt) | [out](subchart-global-helm4-stdout.txt) / [err](subchart-global-helm4-stderr.txt) | [diff](diff-subchart-global-helm3-helm4.txt) |
| `optional-default` | [out](optional-default-helm3-stdout.txt) / [err](optional-default-helm3-stderr.txt) | [out](optional-default-helm4-stdout.txt) / [err](optional-default-helm4-stderr.txt) | [diff](diff-optional-default-helm3-helm4.txt) |
| `missing-no-guard` | [out](missing-no-guard-helm3-stdout.txt) / [err](missing-no-guard-helm3-stderr.txt) | [out](missing-no-guard-helm4-stdout.txt) / [err](missing-no-guard-helm4-stderr.txt) | [diff](diff-missing-no-guard-helm3-helm4.txt) |
| `unquoted-types` | [out](unquoted-types-helm3-stdout.txt) / [err](unquoted-types-helm3-stderr.txt) | [out](unquoted-types-helm4-stdout.txt) / [err](unquoted-types-helm4-stderr.txt) | [diff](diff-unquoted-types-helm3-helm4.txt) |
| `bad-whitespace` | [out](bad-whitespace-helm3-stdout.txt) / [err](bad-whitespace-helm3-stderr.txt) | [out](bad-whitespace-helm4-stdout.txt) / [err](bad-whitespace-helm4-stderr.txt) | [diff](diff-bad-whitespace-helm3-helm4.txt) |
| `indent-vs-nindent` | [out](indent-vs-nindent-helm3-stdout.txt) / [err](indent-vs-nindent-helm3-stderr.txt) | [out](indent-vs-nindent-helm4-stdout.txt) / [err](indent-vs-nindent-helm4-stderr.txt) | [diff](diff-indent-vs-nindent-helm3-helm4.txt) |
| `schema-wrong-type` | [out](schema-wrong-type-helm3-stdout.txt) / [err](schema-wrong-type-helm3-stderr.txt) | [out](schema-wrong-type-helm4-stdout.txt) / [err](schema-wrong-type-helm4-stderr.txt) | [diff](diff-schema-wrong-type-helm3-helm4.txt) |
| `schema-invalid-enum` | [out](schema-invalid-enum-helm3-stdout.txt) / [err](schema-invalid-enum-helm3-stderr.txt) | [out](schema-invalid-enum-helm4-stdout.txt) / [err](schema-invalid-enum-helm4-stderr.txt) | [diff](diff-schema-invalid-enum-helm3-helm4.txt) |
| `schema-missing-required` | [out](schema-missing-required-helm3-stdout.txt) / [err](schema-missing-required-helm3-stderr.txt) | [out](schema-missing-required-helm4-stdout.txt) / [err](schema-missing-required-helm4-stderr.txt) | [diff](diff-schema-missing-required-helm3-helm4.txt) |
| `template-missing-required` | [out](template-missing-required-helm3-stdout.txt) / [err](template-missing-required-helm3-stderr.txt) | [out](template-missing-required-helm4-stdout.txt) / [err](template-missing-required-helm4-stderr.txt) | [diff](diff-template-missing-required-helm3-helm4.txt) |
| `scope-dot-in-range` | [out](scope-dot-in-range-helm3-stdout.txt) / [err](scope-dot-in-range-helm3-stderr.txt) | [out](scope-dot-in-range-helm4-stdout.txt) / [err](scope-dot-in-range-helm4-stderr.txt) | [diff](diff-scope-dot-in-range-helm3-helm4.txt) |
| `helper-collision` | [out](helper-collision-helm3-stdout.txt) / [err](helper-collision-helm3-stderr.txt) | [out](helper-collision-helm4-stdout.txt) / [err](helper-collision-helm4-stderr.txt) | [diff](diff-helper-collision-helm3-helm4.txt) |

## Run-level artifacts

- [render-matrix.csv](render-matrix.csv) — commands, exit codes, file names, hashes, and error excerpts.
- [environment.txt](environment.txt) — date, platform, Python version, and exact Helm versions.
- [lint-helm3.txt](lint-helm3.txt) and [lint-helm4.txt](lint-helm4.txt) — lint output for the unchanged chart.
- [helm-multidoc-values-render-diff.svg](helm-multidoc-values-render-diff.svg) — desktop visualization of the multi-document values difference.
- [helm-multidoc-values-render-diff-mobile.svg](helm-multidoc-values-render-diff-mobile.svg) — mobile visualization of the same recorded result.

The Spanish SVG variants use the `.es.svg` suffix. Regenerate the graphics with `python scripts/build-evidence-graphics.py` after rerunning the matrix.
