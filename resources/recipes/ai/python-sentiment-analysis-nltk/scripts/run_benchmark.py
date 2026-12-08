"""Benchmark VADER on public NLTK corpora: raw vs tutorial-style preprocessing.

Datasets:
  - twitter_samples  : in-domain short social text, binary gold labels
  - movie_reviews    : long documents, binary gold labels
  - product_reviews_1: weakly labeled product-review sentences (see benchlib)

Configurations:
  - raw         : the text exactly as it appears in the corpus
  - preprocessed: lowercase + stopword removal + punctuation stripping
                  + lemmatization, the pipeline most tutorials apply first

Also measures, on movie_reviews, whether scoring the whole document or
averaging sentence-level scores changes the outcome, and how accuracy on
twitter_samples varies with tweet length.

Writes results/benchmark.json and prints a transcript.
"""

import json
from datetime import date

from nltk.sentiment.vader import SentimentIntensityAnalyzer

from benchlib import (
    RESULTS,
    ensure_corpora,
    environment_info,
    evaluate,
    load_movies,
    load_product_weak,
    load_twitter,
    preprocess_tutorial,
)


def length_buckets(rows, sia):
    buckets = {"1-5 words": (1, 5), "6-15 words": (6, 15), "16+ words": (16, 10**9)}
    out = {}
    for name, (low, high) in buckets.items():
        subset = [(t, g) for t, g in rows if low <= len(t.split()) <= high]
        if not subset:
            continue
        result, *_ = evaluate(subset, sia)
        out[name] = result
    return out


def main():
    ensure_corpora()
    sia = SentimentIntensityAnalyzer()

    datasets = {}
    twitter = load_twitter()
    movies = load_movies()
    product, product_stats = load_product_weak()
    datasets["twitter_samples"] = twitter
    datasets["movie_reviews"] = movies
    datasets["product_reviews_weak"] = product

    print(f"corpus sizes: twitter={len(twitter)} movies={len(movies)} product_weak={len(product)}")
    print(f"product weak-label stats: {product_stats}")

    benchmark = {}
    for name, rows in datasets.items():
        for config, preprocess in (("raw", None), ("preprocessed", preprocess_tutorial)):
            result, gold, predicted, compounds = evaluate(rows, sia, preprocess=preprocess)
            benchmark.setdefault(name, {})[config] = result
            print(f"{name:22s} {config:12s} acc={result['accuracy']:.4f} macroF1={result['macro_f1']:.4f} coverage={result['coverage']:.4f}")

    # Long-document experiment: whole-document scoring vs sentence averaging.
    doc_result, *_ = evaluate(movies, sia, aggregation="document")
    sent_result, *_ = evaluate(movies, sia, aggregation="sentence-mean")
    long_document = {"document": doc_result, "sentence-mean": sent_result}
    print(f"movie_reviews document   acc={doc_result['accuracy']:.4f} coverage={doc_result['coverage']:.4f}")
    print(f"movie_reviews sent-mean  acc={sent_result['accuracy']:.4f} coverage={sent_result['coverage']:.4f}")

    # Length sensitivity on short social text.
    buckets = length_buckets(twitter, sia)
    for name, result in buckets.items():
        print(f"twitter length {name:10s} n={result['n']} acc={result['accuracy']:.4f}")

    output = {
        "experiment": "vader-benchmark",
        "date": date.today().isoformat(),
        "environment": environment_info(),
        "methodology": {
            "threshold": 0.05,
            "gold_labels": "binary positive/negative; neutral predictions count as errors",
            "preprocessed": "lowercase + stopword removal + punctuation stripping + lemmatization",
            "product_weak": "weak labels from feature annotations sharing one sign; stress set, not gold",
        },
        "corpus_sizes": {
            "twitter_samples": len(twitter),
            "movie_reviews": len(movies),
            "product_reviews_weak": len(product),
        },
        "product_weak_label_stats": product_stats,
        "benchmark": benchmark,
        "long_document": long_document,
        "twitter_length_buckets": buckets,
    }
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "benchmark.json").write_text(json.dumps(output, indent=2), encoding="utf-8")
    print("wrote results/benchmark.json")


if __name__ == "__main__":
    main()
