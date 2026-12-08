# VADER as a measurable production baseline

Companion code for [Sentiment Analysis with Python and NLTK](https://stackpractices.com/recipes/python-sentiment-analysis-nltk/) on StackPractices.

This is not a collection of usage snippets. It is the benchmark lab behind the
recipe: every number on the page is produced by these scripts, on public NLTK
corpora, with the methodology declared in the output JSON.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate  # .venv\Scripts\activate on Windows
pip install -r requirements.txt
```

The canonical run behind every published number used **Python 3.12.10 and
NLTK 3.10.4 exactly** (Windows 11, AMD64), on 2026-12-08 — the version pair is
recorded in the `environment` field of every `results/*.json` file, so you can
compare your own run against it. `requirements.txt` declares the permissive
range `nltk>=3.10,<4` on purpose: it is meant for adapting the code to your own
pipeline, not for reproducing the published numbers. VADER's lexicon ships
inside NLTK, so a different NLTK version can mean a different lexicon and
different scores; if you need the exact figures on the page, install
`nltk==3.10.4` first. The scripts download
the required NLTK corpora (`vader_lexicon`, `twitter_samples`, `movie_reviews`,
`product_reviews_1`, `punkt`, `stopwords`, `wordnet`) on first run.

## Reproduce the numbers

Run everything from the `scripts/` folder:

```bash
cd scripts

python quickstart.py            # the five-minute baseline, real output
python run_benchmark.py         # raw vs preprocessed on 3 corpora -> results/benchmark.json
python failure_atlas.py         # 26 hand-labeled probes -> results/failure-atlas.{json,csv}
python threshold_sweep.py       # cutoff selection on validation, evaluated on test
python lexicon_coverage.py      # what the lexicon covers, domain terms before/after
python csv_batch.py             # batch pipeline over the included reviews.csv fixture
python throughput_benchmark.py  # texts/sec on your machine, not ours
python score_distribution.py    # where the 10,000 compounds actually land
python build_charts.py          # regenerates the SVG evidence graphics
```

Each script prints a transcript and writes versioned output into `results/`.
The transcripts in this repo are the ones quoted on the page.

## What each experiment answers

| Script | Question |
| --- | --- |
| `run_benchmark.py` | Does tutorial-style preprocessing (lowercase, stopwords, punctuation, lemmatize) help or hurt a lexicon model? Does scoring long documents whole beat sentence averaging? |
| `failure_atlas.py` | Exactly which behaviors work — negation, intensifiers, caps, emoticons — and which fail: sarcasm, domain slang, hashtags, unicode emoji, morphology gaps. |
| `threshold_sweep.py` | Is ±0.05 the right cutoff for your data, and what does moving it cost in coverage? |
| `score_distribution.py` | Why is the validation curve flat — where do compounds land, how much traffic does the cutoff even affect, and are errors symmetric? |
| `lexicon_coverage.py` | How much of your corpus is invisible to the lexicon, and what does a domain update actually change? |
| `throughput_benchmark.py` | Can VADER keep up with your volume as a lightweight streaming baseline? |

## Data

- `data/probes.csv` — 26 hand-labeled probes, one behavior per row, with the
  reason each case matters. Isolation rows (`#BAD` alone, `😍` alone) separate
  lexicon blindness from lucky passes.
- `data/reviews.csv` — 12-row fixture for the batch pipeline, including an
  empty row, unicode, caps and sarcasm, so the example runs with zero setup.

## Caveats

- Gold labels are binary positive/negative; neutral predictions count as
  errors. Real traffic has a neutral class these corpora lack.
- `product_reviews_1` labels are weak: derived from same-sign feature
  annotations (Hu & Liu 2004). Treat those numbers as a stress test, not gold.
- Throughput is a single-process measurement on one machine. Measure on your
  own hardware before sizing anything.
