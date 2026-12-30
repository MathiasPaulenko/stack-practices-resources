# Monolith to microservices migration guide — companion evidence repository

This repository is the evidence package behind the StackPractices guide
*Monolith to Microservices: choosing the first seam with evidence*. The
guide does not ask readers to trust a generic migration story. Its measured
example comes from running the scripts in this repository against a real
open-source monolith.

## What's inside

### 1. A reproducible seam analysis of NetBox

`analysis/analyze_netbox_seams.py` reads NetBox at pinned commit
`f0c1444a0e4d820a9e6805bbb766aed3d6fcda20` and measures the twelve-month
window ending 2026-12-29:

- 1,630 commits in the repository-wide window;
- 582 counted cross-module static import edges;
- 83 counted cross-module Django model relationship edges;
- seven domain modules scored as extraction candidates;
- four platform modules measured but deliberately excluded from the
  extraction ranking.

NetBox is a public, actively maintained Django application. It is a useful
measurement subject because its app boundaries are explicit. The analysis
does **not** claim that NetBox should adopt microservices.

Reproduce it:

```bash
git clone --depth 1 --filter=blob:none --sparse \
  https://github.com/MathiasPaulenko/stack-practices-resources.git companion
cd companion
git sparse-checkout set resources/guides/architecture/monolith-to-microservices-migration-guide
cd resources/guides/architecture/monolith-to-microservices-migration-guide
python -m pip install -r requirements.txt
git clone --filter=blob:none --single-branch --branch main \
  https://github.com/netbox-community/netbox.git .cache/netbox
git -C .cache/netbox checkout f0c1444a0e4d820a9e6805bbb766aed3d6fcda20
python analysis/analyze_netbox_seams.py --repo .cache/netbox --out results
python analysis/render_figures.py
```

The module inventory and role judgment live in
`analysis/netbox-modules.yml`. The exact edge-counting rules, scoring model
and caveats live in `results/methodology.md`.

### 2. Raw datasets

`results/` contains the CSV and JSON artifacts cited in the guide:

| Artifact | What it contains |
|---|---|
| `netbox-import-edges.csv` | every counted cross-module import edge, with file, line and imported surface layer |
| `netbox-edge-layers.csv` | incoming and outgoing import-edge touchpoints per module and surface |
| `netbox-data-edges.csv` | every counted Django model relationship edge, with file and line |
| `netbox-seam-metrics.csv` / `.json` | raw module metrics, role decisions, scores and provenance |
| `netbox-sensitivity.csv` | ranks under five friction-weighting schemes |
| `validation-sample.csv` | deterministic manual-validation sample |
| `analysis-run-20261229.txt` | compact run summary |
| `methodology.md` | measurement and scoring rules |
| `validation-notes.md` | sample review results and precision limits |
| `evidence-notes.md` | external case-study claims mapped to sources |

Headline ranking, measured 2026-12-29:

| Rank | Module | Score | Why it lands there |
|---:|---|---:|---|
| 1 | circuits | 58.6 | medium pressure, comparatively low coupling |
| 2 | virtualization | 52.6 | moderate pressure, weaker cohesion and many outgoing imports |
| 3 | ipam | 52.5 | high pressure, but broad incoming coupling |
| 4 | wireless | 48.7 | lower friction, lower pressure |
| 5 | dcim | 45.2 | highest pressure, highest friction |
| 6 | vpn | 45.1 | lowest friction, low pressure |
| 7 | tenancy | 23.9 | cohesive but broadly depended on |

The important finding is not the ordering itself. It is that the hottest
module (`dcim`, 362 touching commits) is not the safest first extraction,
while the most cohesive small module (`tenancy`) is a shared dependency
rather than a clean first service.

### 3. Sensitivity analysis

`results/netbox-sensitivity.csv` reweights each friction component by +20%
and renormalizes, plus an equal-weights variant. `circuits` remains first in
all five variants. `virtualization` and `ipam` trade second and third, and
`dcim` enters the top three under equal weights. The ranking is therefore a
conversation starter, not a pretend oracle.

### 4. Figures

`analysis/render_figures.py` renders the SVG charts published in the guide
from the generated artifacts. It writes desktop/mobile variants in English
and Spanish to `results/figures/`:

- `monolith-microservices-extraction-landscape*.svg` — change pressure
  versus coupling friction.
- `monolith-microservices-dependency-edges*.svg` — largest undirected
  dependency bridges between candidate modules.
- `monolith-microservices-edge-layers*.svg` — composition of outgoing and
  incoming import touchpoints by imported surface.

### 5. Worksheets

`worksheets/extraction-seam-scorecard.md` is the blank artifact readers can
copy into their own migration workshop.
`worksheets/netbox-scorecard-filled.md` is the same worksheet filled with
the measured NetBox data, including the places where static analysis is not
enough to decide.

## Validation

The deterministic sample contains 20 import edges and 10 data edges. Every
sampled row was checked manually against the pinned NetBox source on
2026-12-30: 20/20 import rows and 10/10 data rows matched the recorded
file, line and target. See `results/validation-notes.md` for examples and
limits. The analyzer's test-file exclusion and surface classification have
a small stdlib test suite:

```bash
python -m unittest analysis/test_analyze_netbox_seams.py
```

## Requirements

Python 3.11+ with the packages in `requirements.txt`; Git for cloning the
pinned NetBox repository. Measured on Windows 11 with Python 3.15.2,
PyYAML 6.0.5 and matplotlib 3.11.2. The scripts use no platform-specific
APIs.

## Licensing note

This companion contains measurements and small quoted references to NetBox
source locations, not a copy of NetBox. NetBox itself is available from
[`netbox-community/netbox`](https://github.com/netbox-community/netbox).
