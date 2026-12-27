# Evidence notes — which source backs which claim

Measured 2026-12-27. Primary sources first; corpus numbers are ours.

## External research

### arXiv:2607.06471 — large-scale characterization of DDD in open source (2026)

- 2,502 verified DDD repositories mined from GitHub; verification
  assisted by LLM classification with human validation (reported
  agreement κ = 0.77 — good, not perfect).
- Adoption inflection around 2017; sustained growth after.
- Language distribution: C# ~34%, TypeScript ~18%, Java ~16% — the
  stereotype of DDD as a Java discipline no longer matches practice.
- 25.3% of the projects have no documented business domain at all —
  consistent with cargo-cult adoption (structure without a model).
- Layered/clean architectures dominate.
- Caveats: GitHub public repos only; self-selected; LLM-assisted
  labeling; "uses DDD" is inferred from structure, not intent.

Backs the claims in: "What 2,502 repositories reveal about real DDD".

### arXiv:2606.23984 — registered report on bounded-context boundary violations (ICSME 2026)

- Frames erosion of bounded-context boundaries in the code as the main
  technical adoption challenge of DDD, not yet quantified at scale.

Backs the claims in: "Where domain models erode".

### Özkan, Babur & van den Brand — "Refactoring with domain-driven design in an industrial context" (Empirical Software Engineering 28(4):94, 2023)

- https://link.springer.com/article/10.1007/s10664-023-10310-1 (open access)
- Action research inside a real product team: legacy system refactored
  along DDD principles, maintainability acceptance measured via mTAM
  (overall score 84 — "acceptable/good" on their scales).
- Evidence that incremental adoption in brownfield systems is practiced
  and measured, not just theorized.

Backs the claims in: "Adopting DDD without a rewrite".

### Eric Evans — "Getting Started with DDD When Surrounded by Legacy Systems" (2013)

- Primary source for the bubble context / bubble context with ACL
  strategy: build the new model inside a bubble with its own data
  access instead of rewriting the legacy core.

Backs the claims in: "Adopting DDD without a rewrite".

## Our own measurements

### results/corpus-20261227.csv

- Domain share of source LOC per repository (2.9%–56.0%).
- Share of test files exercising the domain layer per repository
  (0%–47.2%).
- Qualitative coding of invariant enforcement per repository
  (exception guards, explicit rule objects, assertion concerns,
  result types validated at the repository boundary).

Backs the claims in: "We read the code: what reference repos actually do".

### results/mutation-20261227.txt

- Targeted mutation run over the companion aggregate: 15 mutants,
  12 killed, 3 survivors, 80% mutation score.
- Survivor analysis: M07 (the empty-order guard is partially redundant
  with the positive-total guard — the suite cannot tell which guard
  fired), M14 (exception message text is unspecified behavior), M15
  (timezone awareness of the confirmation timestamp is untested).

Backs the claims in: "The aggregate is a consistency boundary — here's the proof".

### results/test-run-20261227.txt

- Full transcripts of the three invariant suites: Python pytest 16/16,
  Java JUnit 5 15/15, JavaScript node:test 16/16, with versions and
  date.

Backs the same section.
