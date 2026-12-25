# Guía completa de Prompt Engineering para LLMs — laboratorio medido

Companion de la guía:
<https://stackpractices.com/es/guides/complete-guide-llm-prompt-engineering/>

Esto no es una colección de snippets ilustrativos. Es un benchmark pequeño y
reproducible que mide qué cambian de verdad las intervenciones habituales de
prompt en modelos open-weight locales.

## Qué incluye

- `data/cases.json` — corpus sintético versionado: casos límite de
  clasificación, extracción estructurada, aritmética, QA con contexto y sondas de
  inyección de prompt.
- `prompt_lab.py` — runner de Ollama, scorer determinista, caché de respuestas,
  registro de llamadas crudas, agregación y gate de CI.
- `data/raw-calls.jsonl` — una fila por llamada al modelo, con prompt, respuesta,
  latencia, tokens, modelo, tarea, brazo y caso.
- `data/results.jsonl` — una fila evaluada por caso/brazo/modelo. Self-consistency
  y repair se agregan desde sus llamadas subyacentes.
- `data/summary.csv` / `summary.json` — tasa de acierto, cumplimiento del
  contrato, score, latencia, tokens, llamadas por caso y multiplicador de tokens
  frente al brazo base.
- `data/failure-examples.json` — extractos verbatim de fallos usados por la guía.
- `scripts/render_figures.py` — regenera los SVG localizados en desktop/móvil a
  partir del resumen medido.
- `scripts/prepare_ci_sabotage.py` — crea una copia aislada del laboratorio con
  dos etiquetas golden cambiadas para probar que el gate de CI discrimina.
- `figures/` — evidencia SVG generada para la página.
- `captures/llm-prompt-ci-gate.tape` — grabación VHS reproducible del gate de CI
  pasando y luego fallando en la copia saboteada.
- `captures/llm-prompt-ci-gate.mp4` y `-poster.webp` — captura de terminal lista
  para la web usada por la guía.
- `test_prompt_lab.py` — tests del scorer, renderizado de prompts y sabotaje del
  gate CI.

## Requisitos

- Python 3.11+
- Ollama 0.40+ ejecutándose en local
- Modelos usados en la corrida publicada:
  - `llama3.1:8b`
  - `qwen2.5:0.5b`
  - `deepseek-r1:7b` (solo para el brazo aritmético/de razonamiento)
- Opcional, solo para regenerar la captura de terminal: VHS 2+ y ffmpeg

```bash
ollama pull llama3.1:8b
ollama pull qwen2.5:0.5b
ollama pull deepseek-r1:7b
python -m pip install -r requirements.txt
```

## Validar sin llamadas al modelo

```bash
python -m pytest -q test_prompt_lab.py
python prompt_lab.py dry-run
```

## Reproducir la matriz

La primera corrida real registra las llamadas crudas y cachea las respuestas. Al
repetir los mismos prompts se reutiliza la caché, de modo que la latencia y los
tokens medidos siguen perteneciendo a la llamada original.

```bash
python prompt_lab.py run --models llama3.1:8b,qwen2.5:0.5b --workers 4
python prompt_lab.py run --models deepseek-r1:7b --task arithmetic --workers 3 --append-raw
python prompt_lab.py analyze
python scripts/render_figures.py
```

`data/methodology.json` guarda una sola vez la fecha de medición. Los renderers
leen esa fecha de los datos; no ponen una fecha nueva al regenerar figuras.

## Gate de regresión en CI

Usa un brazo medido como gate después de cambiar un prompt de producción:

```bash
python prompt_lab.py ci \
  --model llama3.1:8b \
  --task classification \
  --arm fewshot_boundary \
  --threshold 0.9
```

El comando devuelve código distinto de cero si baja del umbral y escribe
`data/ci-result.json` más `data/ci-raw-calls.jsonl` para depurar.

## Captura de terminal

El MP4 publicado graba el gate cacheado real dos veces: una en el laboratorio
normal y otra en una copia donde `cls-01` y `cls-02` tienen etiquetas esperadas
cambiadas. La primera corrida sale con 0 al pasar 10/10; la segunda sale con 1 al
quedarse en 8/10. Se regenera con VHS y ffmpeg:

```bash
vhs captures/llm-prompt-ci-gate.tape
ffmpeg -y -ss 5.8 -i captures/llm-prompt-ci-gate.mp4 \
  -frames:v 1 -q:v 3 captures/llm-prompt-ci-gate-poster.webp
```

El tape prepara el fixture de sabotaje con `scripts/prepare_ci_sabotage.py` y
ejecuta el mismo comando `prompt_lab.py ci` en ambos directorios.

## Metodología y límites

- Los casos sintéticos mantienen respuestas esperadas deterministas y
  publicables; son un harness de regresión, no un sustituto de tu tráfico real.
- La latencia local de Ollama depende de esta máquina y de si el modelo ya está
  caliente. La comparación durable es el coste relativo en tokens/llamadas, no
  un número universal de milisegundos.
- Self-consistency toma tres muestras a temperatura 0.7. El resto de brazos de
  primera pasada usa temperatura 0.
- Repair añade una segunda llamada solo cuando falla la validación del schema.
- El laboratorio no afirma nada sobre modelos frontier hospedados. Para repetir
  la matriz contra una API, adapta `OllamaClient` y registra provider, snapshot,
  parámetros y precios en `methodology.json`.
