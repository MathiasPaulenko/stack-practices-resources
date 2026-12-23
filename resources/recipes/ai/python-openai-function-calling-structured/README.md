# Structured OpenAI extraction in Python

Runnable companion code for the StackPractices recipe
[OpenAI Structured Outputs in Python](https://stackpractices.com/recipes/python-openai-function-calling-structured/).

The project uses the Responses API and `responses.parse` to turn free text into a typed Pydantic model. The offline probe uses the real OpenAI SDK serialization with a mocked transport, so you can inspect the exact strict JSON Schema and exercise failure branches without an API key or network call.

## Contents

- `structured_extract.py` — production helper with a typed `ProductReview`, strict schema constraints, refusal/incomplete handling, bounded retry for truncated output, and domain exceptions.
- `examples/extract_review.py` — minimal runnable example used verbatim in the recipe.
- `examples/offline_probe.py` — deterministic offline probe of the request schema and failure branches.
- `examples/legacy_chat_parse.py` — migration-safe parsing path for existing Chat Completions integrations.
- `tests/` — pytest suite built on `httpx2.MockTransport`; no OpenAI credentials needed.
- `results/offline-probe.txt` — stable transcript produced by the probe.
- `results/strict-request.json` — exact request payload captured from the real SDK serialization.
- `spec/live-measurements.md` — exact pending design for live mechanism measurements; it is not evidence.
- `main.py` — backward-compatible entry point for the review example.

## Setup

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

## Run the offline checks

No API key is required:

```bash
python -m pytest -q
python -m examples.offline_probe
```

The probe rewrites `results/strict-request.json` deterministically. Its stdout should match `results/offline-probe.txt` exactly.

## Run against the OpenAI API

Set `OPENAI_API_KEY` in the environment first. API calls consume credits.

```bash
python main.py
```

The default model in `structured_extract.py` is `gpt-6.3-astra`, matching the current Responses API documentation. Pin or override it in your own deployment instead of treating the model name as invisible configuration.

## Live evidence status

No live API measurements are checked in because this workspace did not have `OPENAI_API_KEY` available. `spec/live-measurements.md` defines the exact run that remains pending. Do not copy latency, cost, or accuracy numbers from this repository unless you regenerate them with your own key and record the model, SDK version, date, and raw responses.
