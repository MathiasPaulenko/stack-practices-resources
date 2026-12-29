# Extraction seam scorecard

Use one row per candidate module. Fill it during a workshop with the people
who own the code, not from static analysis alone. The score is a sorting aid
for the conversation; it does not approve an extraction.

## 1. Candidate inventory

| Module | Business capability | Owner team | Change pressure evidence | Data owner today | Known consumers |
|---|---|---|---|---|---|
|  |  |  |  |  |  |

## 2. Measured signals

Collect the same measurement window for every module. Twelve months is a
useful default if the repository has enough history.

| Module | Commits touching module | Cross-module imports out/in | Model/data relationships out/in | Internal cohesion ratio | Runtime hot paths touched |
|---|---:|---:|---:|---:|---|
|  |  |  |  |  |  |

Measurement notes:

- Count imports and data edges in both directions. Incoming edges are the
  blast radius other teams will feel when the module moves.
- Keep generated code out of churn and coupling counts.
- Mark UI/form/admin edges separately from runtime/domain edges if your
  static analyzer cannot distinguish them.
- Record the repository commit and measurement date next to the output.

## 3. Dependency-layer check

A candidate is not extractable just because it has few imports. Mark each
layer as clear, unclear or blocking.

| Module | UI/frontend | Runtime calls | Compile/build | Data ownership | Events/jobs | Cache/session |
|---|---|---|---|---|---|---|
|  |  |  |  |  |  |  |

Blocking examples:

- the candidate writes tables owned by another module;
- both sides emit the same business event;
- a shared cache object has no stable contract;
- the module depends on framework internals that would move with it;
- nobody can name the team that owns the candidate after extraction.

## 4. Score the debate

Within one codebase, convert each measured signal to a percentile across the
candidate set. Use the midrank percentile for ties: items with the same value
share the average zero-based rank, then calculate `(mean rank + 1) / (number
of candidates + 1)`.

```text
friction = 0.50 × data-coupling percentile
         + 0.30 × import-coupling percentile
         + 0.20 × (1 - cohesion ratio)

priority = 100 × sqrt(change-pressure percentile × (1 - friction))
```

| Module | Pressure percentile | Data coupling percentile | Import coupling percentile | Cohesion | Friction | Priority |
|---|---:|---:|---:|---:|---:|---:|
|  |  |  |  |  |  |  |

Sensitivity check: rerun the ranking with equal friction weights and with
one weight increased by 20%. If the first candidate changes, the data is not
strong enough to decide by itself. Inspect the concrete edges instead.

## 5. Decision record

| Candidate | Decision | Why | First safe step | Exit/rollback signal | Review date |
|---|---|---|---|---|---|
|  | extract later / modularize first / pilot extraction / do not extract |  |  |  |  |

Rules of thumb:

- Choose **pilot extraction** only when there is a named owner, an explicit
  data boundary, a read-only or low-risk first slice, and a completion
  budget.
- Choose **modularize first** when the candidate is hot but coupled. The
  first safe step is usually a seam inside the monolith, not a network hop.
- Choose **extract later** when incoming dependencies are broad and shallow.
  The module may be shared infrastructure wearing a domain name.
- Choose **do not extract** when the work is motivated by fashion, resume
  value or a performance claim nobody has measured.
