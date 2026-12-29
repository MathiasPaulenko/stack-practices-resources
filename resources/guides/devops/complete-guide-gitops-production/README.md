# GitOps in production, measured: Argo CD vs Flux lab

Companion repository for the StackPractices guide *GitOps in Production: Argo CD vs Flux, Measured*.

This is not a collection of example YAML. It is the reproducible laboratory behind every number in the guide: a local kind cluster where Argo CD and Flux manage identical workloads side by side, plus the harness that mutates, commits, times and records what each controller actually does.

## What you can reproduce here

| Drill | Script | Question answered |
| --- | --- | --- |
| Drift / self-heal | `run_drills.py` | How many seconds until a manual `kubectl scale` is reverted? |
| Repeated mutations | `run_drills.py` | What happens when someone keeps fighting the controller: the same-SHA backoff ladder |
| Commit-to-converge | `run_drills.py` | Seconds from `git push` to the new version running |
| Rollback | `run_drills.py` | What a readiness-broken release does, and how fast `git revert` recovers |
| Secrets | `run_secrets_drill.py` | Flux SOPS decryption end to end, and where plaintext lives in Argo CD |
| Evidence capture | `capture_secret_transcripts.py`, `capture_argocd_ui.py` | The plaintext canary visible in Redis, and the UI during same-SHA suppression |

The measured dataset is versioned in [`lab/results/`](lab/results/): raw CSV/JSON, controller log transcripts, methodology and versions. Nothing in the guide is a claim without a file behind it.

## Requirements

- Docker (Desktop or Engine) running
- `kubectl`, `kind` and `flux` CLIs in PATH — or drop the binaries in `lab/.work/bin/`
- Python 3.11+
- A few GB free for images; the cluster is local and ephemeral

Everything is pinned: kind v0.33.0, `kindest/node:v1.37.0`, Argo CD v3.6.7, Flux v2.10.x. See [`lab/results/methodology.json`](lab/results/methodology.json) for the exact versions and controller tuning used in the published measurements.

## Quick start

```bash
cd lab/scripts

# 1. build the lab (idempotent, ~5-10 min the first time)
python setup_lab.py

# 2. run the measured drills (~20 min, writes lab/results/*.csv|json)
python run_drills.py

# 3. secrets drill: sops/age encryption for flux, redis inspection for argocd
python run_secrets_drill.py
python capture_secret_transcripts.py

# 4. methodology manifest + regenerate the SVG figures from the dataset
python collect_methodology.py
python render_figures.py

# 5. tear everything down
python teardown_lab.py
```

## How the lab is wired

```
host                                kind network
┌─────────────────┐                 ┌──────────────────────────────────┐
│ lab/.work/      │   bind mount    │  gitops-state-githttp container  │
│  state-repo.git ├────────────────►│  smart-HTTP git server (python)  │
└─────────────────┘                 └──────────────▲───────────────────┘
                                                   │ git fetch every 10s
              ┌────────────────────────────────────┴─────────────────┐
              │ kind cluster (kubernetes v1.37)                      │
              │  namespace argocd     ──► apps/argocd ──► gitops-argo│
              │  namespace flux-system ─► apps/flux   ──► gitops-flux│
              └──────────────────────────────────────────────────────┘
```

Both controllers watch the **same git repository**, different paths, identical workloads (3 replicas of a small Python HTTP server). Both are tuned to a 10-second reconcile/poll cadence so the comparison isolates pipeline behavior instead of default intervals. The tunings and the reasons are documented in `methodology.json` — absolute numbers move with the interval, the shape of the difference does not.

Why a custom git server: the controllers must reach the repository from inside the cluster, Docker Desktop does not route host ports into the kind network on Windows, and Flux only accepts `http|https|ssh` remote URLs. `lab/git-http/` is a small smart-HTTP server in front of `git-http-backend`; `lab/app/` is the demo workload with a `/health` endpoint, built in three versions where `1.2.0` fails readiness on purpose.

## Honest limits

kind is not production. No cloud networking, no managed-Kubernetes admission chain, no scale, no noisy neighbors, git fetches are LAN-fast. The guide treats these numbers as *mechanism evidence* — what each controller is designed to do — not as latency promises for your environment. If you rerun the lab and get different absolute numbers with the same shape, that is the expected outcome.

## Layout

```
lab/
  app/                 demo workload (3 versions, one readiness-broken)
  git-http/            smart-HTTP git server used inside the docker network
  sops-tools/          age+sops tooling image for the secrets drill
  desired-state/       initial gitops repository content (both controllers)
  controllers/         argocd Application / flux GitRepository+Kustomization templates
  scripts/             setup / drills / capture / render_figures / teardown
  results/             measured dataset, transcripts, UI captures, methodology (versioned)
  .work/               generated: state repo clone, binaries (gitignored)
```

## License note

Canary secret values are fake by design (`canary-*`). No real credentials appear anywhere in this repository — the age key you generate during the secrets drill is disposable and lives only in your local cluster.
