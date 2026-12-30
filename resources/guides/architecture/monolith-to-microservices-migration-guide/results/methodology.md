# NetBox seam-analysis methodology — measured 2026-12-29

## What this measures

The dataset is a static and historical reading of
[`netbox-community/netbox`](https://github.com/netbox-community/netbox)
at commit `f0c1444a0e4d820a9e6805bbb766aed3d6fcda20` (HEAD commit date:
2026-12-29). The measurement window is 2025-12-29 through 2026-12-29.
Because the commit and cutoff are pinned, re-running the scripts reproduces
this historical measurement instead of moving it forward.

NetBox is a production Django application with explicit app modules. That
makes it useful as a public proxy for the shape of a modular monolith. It is
not evidence that NetBox itself should be decomposed.

## Inputs and reproduction

```bash
git clone --filter=blob:none --single-branch --branch main \
  https://github.com/netbox-community/netbox.git .cache/netbox
git -C .cache/netbox checkout f0c1444a0e4d820a9e6805bbb766aed3d6fcda20
python analysis/analyze_netbox_seams.py --repo .cache/netbox --out results
python analysis/render_figures.py
```

The scripts write:

- `netbox-import-edges.csv` — every counted cross-app static import edge,
  with file, line and the surface layer of the imported module.
- `netbox-edge-layers.csv` — incoming and outgoing import-edge touchpoints
  per module, aggregated by imported surface layer.
- `netbox-data-edges.csv` — every counted cross-app Django model
  relationship edge, with file and line.
- `netbox-seam-metrics.csv` / `.json` — raw metrics, qualitative module
  roles, scores and provenance.
- `netbox-sensitivity.csv` — priority ranks under five friction-weighting
  schemes.
- `validation-sample.csv` — deterministic sample used for manual checking.
- `analysis-run-20261229.txt` — compact run summary.
- `figures/*.svg` — the published figures.

## What counts as an edge

### Import edges

A cross-app import edge is one static Python import statement in production
code whose resolved module belongs to a different NetBox app module.
Relative imports are resolved into the project namespace. Files under a
`tests/` directory, files named `tests.py` or `test_*.py`, migration files
and generated data modules are not edge sources.

Examples of counted edges:

```python
from tenancy.forms import TenancyForm
from wireless.choices import *
```

A star import counts as one edge because the static analyzer cannot know how
many imported names are actually used. Dynamic imports, runtime service
location and imports hidden behind conditional logic are not visible.

When a root-level statement such as `from users import forms` imports a real
submodule, the analyzer records that submodule (`users.forms`) rather than the
module root. Case-sensitive module-file lookup is used so class names do not
become accidental submodules on Windows.

Each import edge also records a coarse target surface:

- `model` — the imported module starts with `<module>.models`.
- `api/graphql` — it starts with `<module>.api` or `<module>.graphql`.
- `form/filter/ui` — it starts with `<module>.forms`, `formfields`,
  `filtersets`, `base_filtersets`, `filterset_mixins`, `tables`, `ui`,
  `views` or `object_actions`.
- `other` — choices, utilities, constants, signals and other module
  surfaces.

`netbox-edge-layers.csv` counts edge touchpoints, not unique edges. An edge
from one shown candidate to another appears once in the source module's
outgoing count and once in the target module's incoming count. Edges involving
platform modules appear only on the side of the module being aggregated. The
classification is mechanical: it says which surface is imported, not whether
that import is on a runtime hot path.

### Data edges

A cross-app data edge is one current `ForeignKey`, `OneToOneField` or
`ManyToManyField` declaration in a model file whose string target is
`app.Model` in another app module. Historical migrations are excluded so the
measurement reflects the current model, not every schema that ever existed.

This intentionally captures only explicit Django relationships. It does not
capture generic foreign keys, shared cache keys, queue payloads, implicit
schema coupling, or queries that reach another module without a model field.

### Churn

`churn_commits_12m` is the number of commits in the window that touched at
least one non-generated file under `netbox/<module>/`. Test files count
because maintaining tests is real work. `migrations/` and `data/` are
excluded because they are generated or bulk reference data rather than the
maintenance seam being measured. `churn_files_12m` counts distinct touched
files per module.

## Module roles and candidates

The objective metrics do not decide whether something is a business
capability. That judgment is coded manually in `analysis/netbox-modules.yml`:

- Domain candidates: `circuits`, `dcim`, `ipam`, `tenancy`, `virtualization`,
  `vpn`, `wireless`.
- Platform modules: `account`, `core`, `extras`, `users`.

`core`, `extras`, `users` and `account` remain in the raw metrics because
they are real modules, but they are not scored as extraction candidates. They
are cross-cutting application platform rather than NetBox business domains.
Edges to and from these platform modules still count in a domain candidate's
coupling totals: replacing a domain boundary with a network boundary does not
erase those dependencies. The shared framework packages `netbox/` and
`utilities/` are outside the module coupling measurement for the same reason.

The dependency-bridge figure is narrower than the score input. It plots only
candidate-to-candidate bridges so the domain shape remains readable; the
score uses all measured module edges, including platform modules.

This qualitative gate is deliberate. A seam detector that treats every
low-friction package as a service candidate will recommend extracting the
framework before it notices the business boundary.

## Scoring model

Only the seven domain candidates receive scores.

- **Pressure**: percentile rank of `churn_commits_12m` among candidates.
- **Import coupling**: percentile rank of incoming plus outgoing cross-app
  import edges.
- **Data coupling**: percentile rank of incoming plus outgoing cross-app
  data edges.
- **Cohesion ratio**: internal import edges divided by internal plus
  outgoing import edges.
- **Friction**: `0.50 × data coupling percentile + 0.30 × import coupling
  percentile + 0.20 × (1 - cohesion ratio)`.
- **Priority**: `100 × sqrt(pressure × (1 - friction))`.

Percentiles use midrank so ties reproduce exactly: items with the same value
share the average zero-based rank, and the percentile is
`(mean rank + 1) / (number of candidates + 1)`. The geometric mean is
intentional: priority falls toward zero when either pressure or ease is low.
The output is a screening aid for a design discussion, not an oracle.

`netbox-sensitivity.csv` reruns the score with each friction weight raised
20% and renormalized, plus equal weights. Circuits stays first in all five
variants. The second and third positions move between IPAM and
virtualization, so the data supports a debate between them rather than a
pretend precise ranking.

## Manual validation

The deterministic sample in `validation-sample.csv` contains 20 import edges
and 10 data edges. On 2026-12-29 every sampled row was checked against the
source file and line at the pinned commit:

- 20/20 import rows matched an explicit import statement resolving to the
  recorded target module.
- 10/10 data rows matched a Django relationship declaration whose `to=`
  target matched the recorded `app.Model`.

This validates syntactic extraction. It does not validate semantic
importance: an import used only in an admin form and an import on a hot
runtime path count the same.

## Caveats

1. **NetBox is not a failed monolith.** It is a public, actively maintained
   Django application used here because its boundaries are inspectable. The
   dataset demonstrates how to measure seams; it does not claim NetBox needs
   microservices.
2. **Static analysis misses runtime coupling.** Generic relations, dynamic
   imports, jobs, cache behavior, queue messages and external API callers do
   not appear in these counts.
3. **All edges are not equal.** A hot-path dependency is worse than an edge
   in a rarely used form. Use the dataset to generate questions, then read
   the code paths that matter.
4. **Churn is a proxy, not pain.** Commits can mean healthy iteration as
   well as coordination cost. The measurement cannot see deploy duration,
   review waiting time or incident cost.
5. **LOC counts maintenance surface, not quality.** Test files are included
   and generated data/migrations are excluded. Do not compare these numbers
   with repository-wide LOC counters that use different rules.
6. **The score is ordinal inside this corpus.** Percentiles are computed
   across seven modules in one repository. They are not transferable units
   across codebases.
