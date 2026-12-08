# VADER como baseline de producción medible

Código companion de [Análisis de sentimiento con Python y NLTK](https://stackpractices.com/es/recipes/python-sentiment-analysis-nltk/) en StackPractices.

Esto no es una colección de snippets de uso. Es el laboratorio de benchmark
detrás de la receta: cada número de la página lo producen estos scripts, sobre
corpus públicos de NLTK, con la metodología declarada en los JSON de salida.

## Instalación

```bash
python -m venv .venv
source .venv/bin/activate  # .venv\Scripts\activate en Windows
pip install -r requirements.txt
```

La corrida canónica detrás de cada número publicado usó **Python 3.12.10 y
NLTK 3.10.4 exactamente** (Windows 11, AMD64), el 2026-12-08 —el par de
versiones queda registrado en el campo `environment` de cada `results/*.json`,
para que puedas comparar tu propia corrida—. `requirements.txt` declara el
rango permisivo `nltk>=3.10,<4` a propósito: está pensado para adaptar el
código a tu pipeline, no para reproducir los números publicados. El léxico de
VADER se distribuye dentro de NLTK, así que otra versión de NLTK puede
significar otro léxico y otros scores; si necesitas las cifras exactas de la
página, instala primero `nltk==3.10.4`. Los scripts descargan
los corpus de NLTK necesarios (`vader_lexicon`, `twitter_samples`,
`movie_reviews`, `product_reviews_1`, `punkt`, `stopwords`, `wordnet`) en la
primera ejecución.

## Reproducir los números

Ejecuta todo desde la carpeta `scripts/`:

```bash
cd scripts

python quickstart.py            # la baseline de cinco minutos, salida real
python run_benchmark.py         # crudo vs preprocesado en 3 corpus -> results/benchmark.json
python failure_atlas.py         # 26 probes etiquetados a mano -> results/failure-atlas.{json,csv}
python threshold_sweep.py       # selección del cutoff en validación, evaluado en test
python lexicon_coverage.py      # qué cubre el léxico, términos de dominio antes/después
python csv_batch.py             # pipeline en lote sobre el fixture reviews.csv incluido
python throughput_benchmark.py  # textos/seg en tu máquina, no en la nuestra
python score_distribution.py    # dónde caen realmente los 10.000 compounds
python build_charts.py          # regenera los SVG de evidencia
```

Cada script imprime un transcript y escribe salidas versionadas en `results/`.
Los transcripts de este repo son los que cita la página.

## Qué responde cada experimento

| Script | Pregunta |
| --- | --- |
| `run_benchmark.py` | ¿El preprocessing típico de tutoriales (minúsculas, stopwords, puntuación, lematización) ayuda o daña a un modelo de léxico? ¿Puntuar documentos largos enteros supera a promediar frases? |
| `failure_atlas.py` | Qué comportamientos funcionan exactamente —negación, intensificadores, mayúsculas, emoticonos— y cuáles fallan: sarcasmo, jerga de dominio, hashtags, emoji Unicode, huecos de morfología. |
| `threshold_sweep.py` | ¿Es ±0,05 el cutoff correcto para tus datos y qué cuesta moverlo en cobertura? |
| `score_distribution.py` | ¿Por qué la curva de validación es plana — dónde caen los compounds, a cuánto tráfico afecta el cutoff y son los errores simétricos? |
| `lexicon_coverage.py` | Cuánto de tu corpus es invisible para el léxico y qué cambia de verdad una actualización de dominio. |
| `throughput_benchmark.py` | ¿Puede VADER seguir tu volumen como baseline ligera de streaming? |

## Datos

- `data/probes.csv` — 26 probes etiquetados a mano, un comportamiento por fila,
  con el motivo de cada caso. Las filas de aislamiento (`#BAD` solo, `😍` solo)
  separan la ceguera del léxico de los aciertos de suerte.
- `data/reviews.csv` — fixture de 12 filas para el pipeline en lote, con una
  fila vacía, Unicode, mayúsculas y sarcasmo, para que el ejemplo corra sin
  preparación.

## Caveats

- Las etiquetas gold son binarias positivo/negativo; las predicciones neutral
  cuentan como errores. El tráfico real tiene una clase neutral que estos
  corpus no tienen.
- Las etiquetas de `product_reviews_1` son débiles: derivadas de anotaciones
  de features con un mismo signo (Hu & Liu 2004). Trata esos números como
  prueba de estrés, no como gold.
- El throughput es una medición en un solo proceso y una sola máquina. Mide en
  tu propio hardware antes de dimensionar nada.
