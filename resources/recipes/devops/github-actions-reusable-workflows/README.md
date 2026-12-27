# GitHub Actions Reusable Workflows — Verified Contract

Companion code for the StackPractices recipe:
https://stackpractices.com/recipes/github-actions-reusable-workflows/

This companion is not a catalog of look-alike workflow examples. It is a small contract laboratory: the reusable Node CI workflow is executable, the caller repository is separate, and the edge cases are exercised against real GitHub Actions runs.

## Canonical artifacts

| File | Purpose |
|---|---|
| `.github/workflows/reusable-node-ci.yml` | Reusable Node CI contract with typed inputs, one required secret, narrowed permissions, and two workflow outputs |
| `.github/workflows/caller-ci.yml` | Cross-repository caller pinned to the verified commit SHA |
| `fixture/` | Minimal npm consumer project used by the caller repository |

The reusable workflow also exists at the repository root as `.github/workflows/contract-node-ci.yml`. GitHub Actions only executes workflows from that location. The resource copy is byte-identical and is the canonical artifact copied by the recipe.

## Contract probes

Files in `harness/` define the caller-side scenarios used to verify behavior that prose often describes without evidence:

| Scenario | Question |
|---|---|
| `contract-happy-path.yml` | Do inputs, secrets, outputs, checkout context, and artifact URLs cross the boundary as documented? |
| `contract-missing-input.yml` | What happens when a required input is absent? |
| `contract-wrong-type.yml` | What happens when a boolean input receives a string? |
| `contract-secret-omitted.yml` | What happens when a required secret mapping is absent? |
| `contract-secret-empty.yml` | Is a mapped-but-missing secret the same as an omitted mapping? |
| `contract-environment.yml` | Which secret wins when repository and environment values share a name? |
| `contract-matrix-outputs.yml` | Which matrix cell writes the single aggregated output? |
| `contract-permissions.yml` | Can a called workflow widen permissions denied by the caller? |
| `contract-permissions-allowed.yml` | Does the same permission probe succeed when the caller grants `actions: read`? |
| `contract-rerun.yml` | Which reusable workflow revision is used by re-run failed jobs and re-run all jobs? |

The callee-side probe workflows live at the repository root because that is the only location GitHub Actions executes. Copies in `harness/` mirror those probe sources; the evidence JSON records the exact pinned revisions and attempts used by the experiment.

## Evidence

`evidence/workflow-call-contract-runs.json` records the public run IDs, conclusions, relevant log excerpts, commit SHAs, and reproduction commands. `evidence/matrix-timing.json` is collected from the public GitHub Actions jobs API by `collect-matrix-timing.py`. The contract matrix SVG files are generated from the first JSON; the timing charts are generated from the second. None of them is drawn by hand.

## Reproduce

1. Create a separate public consumer repository.
2. Copy `fixture/` and the desired caller workflow from `harness/caller-workflows/` into it.
3. Pin the `uses:` reference to a commit SHA from `MathiasPaulenko/stack-practices-resources`.
4. Create the synthetic `CONTRACT_TOKEN` repository secret for the happy path. For the environment probe, create a `staging` environment plus the repository/environment sentinel secrets described in the evidence JSON.
5. Dispatch the caller workflow with `gh workflow run` and inspect the run with `gh run view --log`.

The re-run scenario also needs control over the callee ref. To reproduce it rather than inspect the public run, copy the probe into a repository you control, point the caller at that copy, reset the ref to the v1 content, dispatch the caller, advance the ref to the v2 content, and then compare re-run failed jobs with re-run all jobs.

Do not use real credentials for this laboratory. The secret values are sentinels whose SHA-256 hashes are embedded in the environment probe.
