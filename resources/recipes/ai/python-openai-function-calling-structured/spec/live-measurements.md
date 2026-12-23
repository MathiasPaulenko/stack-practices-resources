# Pending live-measurement spec

This is a specification, not evidence. No numeric result in this file may be cited until the run exists under `results/live/`.

## Question

Which extraction mechanism produces the best operational trade-off for Python callers: prompt-only JSON, JSON mode, strict JSON Schema through `responses.parse`, or strict function calling?

## Required run design

- Corpus: 12 short business texts with manual labels. Include clean extraction, missing fields, contradictory sentiment, numbers written as words, markdown fences, instructions embedded in the input, and one input that requires a safety refusal.
- Mechanisms: prompt-only JSON, `json_object`, `responses.parse` with the Pydantic model in `structured_extract.py`, and strict function calling with an equivalent schema.
- Repetitions: 3 per corpus row and mechanism.
- Model and SDK: pin both in the result manifest. Use the same model for every mechanism unless one API rejects the combination, and record that rejection as the outcome instead of substituting another model.
- Per-call fields: mechanism, fixture id, repetition, HTTP status, API error type, JSON parses, schema validates, per-field semantic match, refusal, incomplete reason, latency ms, input tokens, output tokens, model, SDK version.
- Raw artifacts: one JSONL per mechanism plus `summary.csv` and a manifest with model, SDK, fixture hash, and measurement date. Do not overwrite older runs.

## Suggested command shape

```bash
python -m examples.live_matrix \
  --fixtures fixtures/reviews.jsonl \
  --repetitions 3 \
  --output results/live/run-YYYYMMDD-HHMMSS
```

The harness does not exist yet because this workspace had no `OPENAI_API_KEY`. Implementing it without running it against the real API would not satisfy the evidence requirement.
