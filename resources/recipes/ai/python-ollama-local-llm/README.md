# Resilient Python Client and Benchmark Harness for Local Ollama

Companion code and reproducible empirical benchmark harness for the StackPractices recipe:
**[Run LLMs Locally with Ollama for Private Inference](https://stackpractices.com/recipes/python-ollama-local-llm/)** (Spanish: **[Ejecuta LLMs localmente con Ollama para inferencia privada](https://stackpractices.com/es/recipes/python-ollama-local-llm/)**).

## Overview

This repository provides:
1. `client.py`: Production-grade client wrapping `ollama.Client` with pre-flight healthcheck (`httpx.ConnectError` circuit catch), real-time streaming with token throughput telemetry (`tokens/sec`), Pydantic v2 structured JSON schema decoding, closed-loop tool calling, and VRAM lifetime management (`keep_alive`).
2. `benchmark_harness.py`: Executable empirical measurement script that runs against a local Ollama instance and records raw runs and medians for:
   - Cold start vs Warm start Time-To-First-Token (TTFT)
   - Throughput: Raw text vs Pydantic v2 constrained grammar decoding
   - GPU VRAM footprint across context window sizes (`num_ctx`: 2048, 8192, 16384)
3. `benchmark-results.json`: Versioned empirical dataset containing full hardware metadata, model digest, raw runs, and statistical medians.
4. `render_benchmark_svgs.py`: Automated SVG renderer that compiles `benchmark-results.json` into responsive desktop and mobile visual evidence SVGs with zero hardcoded measurement literals.
5. `test_client.py`: Automated test suite verifying error handling, telemetry arithmetic, Pydantic schema validation, tool calling, and discriminating sabotage checks.

## Environment & Methodology

- **Host OS**: Windows 11 (NT 10.0.26300)
- **CPU**: AMD Ryzen 9 9950X3D 16-Core Processor (32 logical processors)
- **RAM**: 64 GB DDR5
- **GPU**: NVIDIA GeForce RTX 5070 Ti (16,303 MiB VRAM, Driver 621.47, CUDA 13.5)
- **Ollama Runtime**: v0.40.17
- **Model**: `llama3.2:3b` (Q4_K_M, Digest: `a80c4f17acd5`)
- **Python**: 3.15.2 with `ollama==0.6.5` and `pydantic==2.14.3`

## Quickstart

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Verify Local Ollama Daemon

Ensure Ollama is running and has pulled the reference model:

```bash
ollama serve
ollama pull llama3.2:3b
```

### 3. Run the Client

```bash
python client.py
```

### 4. Run the Benchmark Harness

To reproduce the measurements and regenerate `benchmark-results.json`:

```bash
python benchmark_harness.py
```

### 5. Render Evidence SVGs from Dataset

```bash
python render_benchmark_svgs.py
```

### 6. Run Test Suite

```bash
pytest test_client.py -v
```
