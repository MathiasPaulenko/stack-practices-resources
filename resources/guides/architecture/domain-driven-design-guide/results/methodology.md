# Corpus methodology — measured 2026-12-27

## What this is

A purposive sample of six public repositories that the DDD literature,
vendor documentation or community canon cite as reference
implementations. Every repository was shallow-cloned and analyzed at a
pinned commit (see `corpus/repos.yml`). The scripts in `corpus/`
reproduce every number in `results/corpus-20261227.csv`.

## Selection criteria

Inclusion:

1. Publicly cited as a DDD reference implementation — in a book
   (Vernon's IDDD samples, Percival & Gregory's cosmicpython), in vendor
   architecture documentation (dotnet/eShop), or in community canon
   (kgrzybek's modular monolith, Sairyss's hexagon, citerus/dddsample).
2. Inspectable source at a pinned commit.
3. Language coverage across at least three ecosystems (here: C#, Java,
   TypeScript, Python).

Exclusion: toy "hello-ddd" repos with a single aggregate and no tests,
forks, and repos whose main branch is a redirect (the archived
`dotnet-architecture/eShopOnContainers`, replaced by `dotnet/eShop`).

## What the columns mean

- `source_files` / `source_loc`: files and lines matching
  `source_globs`, counted with blank lines included. LOC here means
  physical lines, not statements — it measures share, not size.
- `domain_files` / `domain_loc`: the subset matching `domain_globs`.
  What counts as "domain" was decided per repository by reading its
  module/package layout, not by filename heuristics: for eShop it is
  the `Ordering.Domain` project; for modular-monolith every
  `Domain/` folder under `src/Modules`; for dddsample the
  `se.citerus.dddsample.domain` package; for IDDD the `domain` package
  of each gradle module; for hexagon each module's `domain/` folder;
  for cosmicpython `src/allocation/domain`.
- `test_files` / `domain_test_files`: test files overall vs test files
  that exercise the domain layer directly (unit tests of aggregates,
  entities and value objects — not API, e2e, or repository tests).
- `event_files` / `rule_files`: files defining domain events, and files
  defining explicit business-rule objects (only modular-monolith has
  the latter — 98 of them).
- The qualitative fields (`invariant_location`, `enforcement_style`,
  `boundary_mechanism`, `invariant_tests`) were coded by reading the
  source at the pinned commit. Notes per repo are in `repos.yml`.

## Caveats — read before reusing these numbers

1. **This is not a random sample.** Six purposively chosen reference
   implementations cannot estimate how DDD is practiced in general.
   For scale, see the 2,502-repository characterization in
   arXiv:2607.06471 — this corpus adds the qualitative depth an
   automated pipeline cannot have (where invariants live, how they are
   enforced, whether anyone tests them).
2. **Reference implementations are written to teach.** They are plausibly
   cleaner than production systems. Treat the numbers as an upper bound
   of discipline, not a median.
3. **Domain-share depends on what the repo includes.** eShop ships the
   full microservice infrastructure (APIs, migrations, integration
   events); a monolith ships less plumbing per unit of domain. The 2.9%
   vs 56.0% spread is partly architectural shape, not only diligence.
4. **"Domain test files" counts files, not assertions.** A file with
   one test weighs the same as one with forty.
5. Repositories evolve. Every number is valid only at the pinned
   commit on the measurement date.
