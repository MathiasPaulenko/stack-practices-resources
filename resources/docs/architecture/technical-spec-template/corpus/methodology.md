# Corpus methodology

Extraction date: 2026-12-13.

## Selection

The corpus has 11 public design documents, enhancement proposals, and RFCs from CockroachDB, Kubernetes, OpenShift, and Rust. The sample is deliberately narrow: open engineering documents whose full text is public and machine-readable. It is not a statistically representative sample of the whole software industry, and the page should not present it as one.

Inclusion criteria:

- complete document, not only a blank template;
- public canonical source in a version-controlled repository;
- markdown text that can be inspected without a login;
- design, enhancement, or RFC content rather than user documentation.

The raw URLs in `corpus.csv` are pinned to the repository commits listed there, so the coding can be rechecked even if the branches change later.

## Coding rule

Each column is coded `1` only when the document contains substantive content for that practice. A heading that is empty, `N/A`, or just process scaffold is coded `0`. This matters: several documents carry headings inherited from their process template without filling them.

Column meanings:

- `goals`: explicit goals, aims, or design objectives. A general motivation paragraph is not enough; the objective itself must be stated.
- `non_goals`: substantive exclusions or non-goals, whether in a dedicated section or in explicit scope statements such as "this RFC is not proposing...".
- `alternatives`: real rejected alternatives or rationale against other designs.
- `drawbacks`: substantive costs, downsides, or trade-offs of the chosen design.
- `open_questions`: unresolved/open questions, including resolved questions still visible in the document.
- `risks`: explicit risks and mitigations.
- `test_plan`: planned or implemented verification work.
- `acceptance_or_graduation`: acceptance criteria, graduation criteria, or explicit success gates.
- `rollout_upgrade_rollback`: rollout, migration, upgrade/downgrade, or rollback handling.
- `implementation_history`: substantive implementation or change history inside the document.
- `approval_metadata`: reviewer/approver metadata in the document itself.
- `requirement_ids`: stable requirement identifiers such as `FR-1`, `NFR-1`, or `REQ-1`.

The coding was manual after reading the documents; headings alone were not enough. `corpus.csv` includes a short note wherever a scaffolded section was coded zero.

## What this corpus can support

It supports directional statements such as “alternatives and drawbacks are common in public design/RFC processes” or “stable requirement IDs are absent from this sample.” It does not support industry-wide percentages. Percentages shown on the page are percentages of these 11 documents only.
