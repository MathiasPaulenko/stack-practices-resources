# Complete Guide to LLM Prompt Engineering — measured lab

Companion lab for the guide:
<https://stackpractices.com/guides/complete-guide-llm-prompt-engineering/>

This is not a collection of illustrative snippets. It is a small, reproducible
benchmark that measures what common prompt interventions actually change on
local open-weight models.

## What is included

- `data/cases.json` — versioned synthetic corpus: classification boundary cases,
  structured extraction, arithmetic, grounded policy QA, and prompt-injection
  probes.
- `prompt_lab.py` — Ollama runner, deterministic scorer, response cache, raw-call
  recorder, aggregation, and CI gate.
- `data/raw-calls.jsonl` — one row per model invocation, with prompt text,
  response, latency, token counts, model, task, arm, and case id.
- `data/results.jsonl` — one scored row per case/arm/model. Self-consistency and
  repair are aggregated from their multiple underlying calls.
- `data/summary.csv` / `summary.json` — pass rate, contract rate, score, latency,
  token usage, calls per case, and token multiplier versus the baseline arm.
- `data/failure-examples.json` — selected verbatim failure excerpts used by the
  guide.
- `scripts/render_figures.py` — regenerates the localized desktop/mobile SVG
  charts from the measured summary.
- `scripts/prepare_ci_sabotage.py` — builds an isolated lab copy with two golden
  labels flipped, used to prove that the CI gate discriminates.
- `figures/` — generated SVG evidence used by the page.
- `captures/llm-prompt-ci-gate.tape` — reproducible VHS recording of the CI gate
  passing and then failing in the sabotaged copy.
- `captures/llm-prompt-ci-gate.mp4` and `-poster.webp` — web-ready terminal
  capture used by the guide.
- `test_prompt_lab.py` — scorer, prompt-rendering, and CI-sabotage tests.

## Requirements

- Python 3.11+
- Ollama 0.40+ running locally
- Models used in the published run:
  - `llama3.1:8b`
  - `qwen2.5:0.5b`
  - `deepseek-r1:7b` (arithmetic/reasoning arm only)
- Optional, only to regenerate the terminal capture: VHS 2+ and ffmpeg

```bash
ollama pull llama3.1:8b
ollama pull qwen2.5:0.5b
ollama pull deepseek-r1:7b
python -m pip install -r requirements.txt
```

## Validate without model calls

```bash
python -m pytest -q test_prompt_lab.py
python prompt_lab.py dry-run
```

## Reproduce the matrix

The first live run records raw calls and caches model responses. Re-running the
same prompts reuses the cache, so the measured latency/token values remain tied
to the original call instead of being silently replaced.

```bash
python prompt_lab.py run --models llama3.1:8b,qwen2.5:0.5b --workers 4
python prompt_lab.py run --models deepseek-r1:7b --task arithmetic --workers 3 --append-raw
python prompt_lab.py analyze
python scripts/render_figures.py
```

`data/methodology.json` stores the original measurement date once. Renderers
read that date from the data; they do not stamp a new date when figures are
regenerated.

## CI regression gate

Use one measured arm as a prompt gate after changing a production prompt:

```bash
python prompt_lab.py ci \
  --model llama3.1:8b \
  --task classification \
  --arm fewshot_boundary \
  --threshold 0.9
```

The command exits non-zero below the threshold and writes `data/ci-result.json`
plus `data/ci-raw-calls.jsonl` for debugging.

## Terminal capture

The published MP4 records the real cached gate twice: once in the normal lab and
once in a copy where `cls-01` and `cls-02` have flipped expected labels. The
first run exits 0 at 10/10; the second exits 1 at 8/10. Regenerate it with VHS
and ffmpeg:

```bash
vhs captures/llm-prompt-ci-gate.tape
ffmpeg -y -ss 5.8 -i captures/llm-prompt-ci-gate.mp4 \
  -frames:v 1 -q:v 3 captures/llm-prompt-ci-gate-poster.webp
```

The tape prepares the sabotage fixture with `scripts/prepare_ci_sabotage.py` and
executes the same `prompt_lab.py ci` command in both directories.

## Methodology and limits

- Synthetic cases keep expected answers deterministic and publishable; they are
  a regression harness, not a proxy for every production workload.
- Local Ollama latency depends on this machine and whether a model is warm. The
  durable comparison is relative token/call cost, not a universal millisecond
  number.
- Self-consistency samples three times at temperature 0.7. Other first-pass arms
  run at temperature 0.
- Repair adds a second model call only when schema validation fails.
- The lab does not claim hosted frontier-model behavior. To reproduce the same
  matrix on an API provider, adapt `OllamaClient` and record the provider,
  snapshot, parameters, and prices in `methodology.json`.
