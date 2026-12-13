# Deployment Strategies — Companion Resources

Runnable companion for [Deployment Strategies: Blue-Green, Canary & Rolling Compared](https://stackpractices.com/guides/deployment-strategies-guide/).

The main artifact is a reproducible Kubernetes experiment: the same stateless service, the same traffic, and the same defective release are run through rolling, blue-green, and automated canary control loops. The runner writes raw request logs, pod-count samples, CSV/JSON aggregates, and SVG charts. The older Flagger, Argo, and Terraform examples are kept as implementation starting points, but they are not the source of the measurements.

## What the experiment measures

- Maximum share of requests answered by the defective version, measured as the largest v2 fraction in a one-second bucket with at least 10 responses
- Requests and failed requests served by that version
- Time from release trigger to the first defective response
- Time from the first observed error to detection
- Time from rollback/abort to the last defective response
- Peak pod count and capacity allocated during the release, normalized to each arm's serving baseline

The defective version returns HTTP 500 for every third request on each bad pod. The load generator runs inside the cluster and sends 30 requests per second by default.

## Requirements

- Docker running locally
- `kubectl`
- kind v0.33.x available in `PATH` or passed with `--kind-bin`
- Python 3.11 or newer
- Network access on first setup to pull the kind node, Prometheus, and Argo Rollouts images/manifests

No Python packages outside the standard library are required.

## Run the experiment

From this directory:

```bash
python scripts/run_experiment.py --runs 10
python scripts/build_charts.py
```

If `kind` is not in `PATH`:

```bash
python scripts/run_experiment.py --runs 10 --kind-bin /path/to/kind
python scripts/teardown.py --kind-bin /path/to/kind
```

Useful variants:

```bash
# One smoke run of one arm
python scripts/run_experiment.py --runs 1 --arms canary --output results/smoke

# Reuse the existing cluster and image
python scripts/run_experiment.py --runs 10 --skip-setup --skip-build

# Remove the lab cluster
python scripts/teardown.py
```

The first run creates the `deployment-strategies-lab` kind cluster, builds `deployment-lab-app:1.0.0`, installs Prometheus, and installs Argo Rollouts v1.10.2. Argo is applied with server-side apply because its CRD annotations exceed the client-side apply size limit.

## Outputs

| Path | Contents |
|------|----------|
| `results/deployment-strategies-measurements.json` | Metadata, per-run measurements, median/mean/min/max/quartile summary |
| `results/deployment-strategies-measurements.csv` | Flat per-run table |
| `results/raw/deployment-strategies-measurements-*-run-*.log` | One CSV row per HTTP request: timestamp, status, version, latency |
| `results/raw/deployment-strategies-measurements-*-run-*-pods.json` | Pod-count samples collected during the run |
| `results/charts/deployment-control-loop-*.svg` | Localized desktop and mobile charts generated from the JSON summary |
| `results/charts/deployment-traffic-timeline-*.svg` | Localized second-by-second traffic charts built from raw request logs for representative median runs |
| `results/charts/deployment-capacity-timeline-*.svg` | Localized capacity-over-time charts built from raw pod-count samples for the same representative runs |
| `results/captures/deployment-canary-abort.mp4` | Trimmed terminal capture of canary measurement run 10 |

## Terminal capture evidence

`results/captures/deployment-canary-abort.mp4` is the trimmed capture of measurement run 10 in the published dataset. The terminal output is live `kubectl` state plus cumulative v2 request/error counts read from the load-generator log; it is not a replay or a mocked terminal. In that run Argo marks the analysis failed, sets the rollout to degraded, and aborts after 82 v2 responses and 27 v2 errors. Those counts match `deployment-strategies-measurements-canary-run-10.log` and the JSON row for canary run 10.

`scripts/canary-abort.tape` is the VHS tape used for that capture. It was started while the batch runner was beginning canary run 10, so it uses `--observe-existing --run-index 10`. To record a fresh standalone run instead, execute:

```bash
python scripts/capture_canary_demo.py
```

The published MP4 was trimmed with ffmpeg to remove static tail frames. VHS 2.0 writes the source recording; ffmpeg is only used for duration trimming and web-compatible H.264 output.

## Test the harness

From this directory:

```bash
python -m unittest discover -s tests -p 'test_*.py'
cd app
python -m unittest test_app.py
```

## Methodology and limits

The experiment is deliberately small enough to run on a laptop. That is also its boundary.

- Rolling uses four replicas, `maxSurge: 1`, and `maxUnavailable: 0`.
- Blue-green keeps two blue replicas serving v1 and two warm green replicas already running defective v2. The trigger flips the Service selector to green; rollback flips it back.
- Canary uses Argo Rollouts without mesh traffic routing. With four replicas, the first 25% step approximates the split as one canary pod and three stable pods. Because this is a basic canary, Argo redistributes the same four replicas instead of keeping four stable pods plus an extra canary. A traffic-routed canary has different capacity math.
- Rolling and blue-green do not include a controller-level abort mechanism in this harness. The runner applies the same decision rule externally: evaluate the success rate of v2 responses over a five-second window every two seconds and roll back after two consecutive windows below 90%.
- The canary uses the same five-second Prometheus rate window, two-second evaluation interval, and 90% threshold. `failureLimit: 1` means Argo tolerates one failed measurement and aborts on the second.
- The analysis expression treats an empty Prometheus series as successful so the rollout is not failed before the first v2 scrape exists. That startup simplification is visible in `manifests/canary.yaml`; a production analysis should distinguish "no traffic yet" from "the monitoring pipeline is broken".
- Canary timings include the real observability path: application scrape, Prometheus rate window, Argo measurement interval, and controller reconciliation. Their spread across the ten runs is part of the result, not noise to average away.
- Rolling and blue-green rollback is scripted immediately after detection. Treat those timings as a technical lower bound for the control plane, not as an estimate of human incident response.
- Small negative values in `rollback_start_to_last_v2_s` mean the last v2 response and the abort timestamp are within the clock/event ordering resolution of the lab. Treat them as approximately zero; the raw values are preserved in the dataset.
- kind does not reproduce cloud load balancer propagation, public DNS, real traffic bursts, noisy neighbors, databases, writes, queues, or multi-zone networking.
- The service is stateless. Schema compatibility and irreversible side effects are deliberately outside the measured control loop.

Use the numbers to compare mechanisms under these declared conditions. Do not quote them as production timings.

## Implementation examples

| File | What it is | Requirements |
|------|------------|--------------|
| `flagger-canary.yaml` | Automated canary for a Kubernetes `Deployment` with metric analysis and auto-rollback | [Flagger](https://flagger.app/) installed in the cluster, Prometheus for metrics |
| `rollout-canary.yaml` | Standalone `Rollout` + `AnalysisTemplate` example | [Argo Rollouts](https://argoproj.github.io/rollouts/) controller, Prometheus |
| `alb-bluegreen.tf` | Blue-green behind an AWS ALB: two target groups, weighted listener rule, `live_target` variable for cutover/rollback | Terraform ≥1.5, AWS provider |

```bash
kubectl apply -f flagger-canary.yaml
kubectl apply -f rollout-canary.yaml
terraform plan -var 'live_target=green'
terraform plan -var 'live_target=blue'
```

`Rollout` and `AnalysisTemplate` belong to Argo Rollouts, not Argo CD. Blue-green duplicates application-layer capacity; keep one shared database and make schema changes expand-contract. The static canary thresholds are starting points, not universal production values.
