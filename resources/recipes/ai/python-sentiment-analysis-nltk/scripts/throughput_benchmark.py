"""Measure VADER throughput on this machine, single process.

Not a promise about your hardware — a reproducible measurement with the
environment printed next to it. Run it yourself before sizing anything.

Writes results/throughput.json and prints a transcript.
"""

import json
import time
from datetime import date

from nltk.sentiment.vader import SentimentIntensityAnalyzer

from benchlib import RESULTS, ensure_corpora, environment_info, load_movies, load_twitter


def time_scoring(sia, texts, repeat=1):
    start = time.perf_counter()
    count = 0
    for _ in range(repeat):
        for text in texts:
            sia.polarity_scores(text)
            count += 1
    elapsed = time.perf_counter() - start
    return {"texts": count, "seconds": round(elapsed, 3), "texts_per_second": round(count / elapsed)}


def main():
    ensure_corpora()
    sia = SentimentIntensityAnalyzer()

    tweets = [text for text, _ in load_twitter()]
    movies = [text for text, _ in load_movies()]

    short = time_scoring(sia, tweets)
    long_docs = time_scoring(sia, movies)

    avg_tweet_chars = round(sum(len(t) for t in tweets) / len(tweets))
    avg_movie_chars = round(sum(len(t) for t in movies) / len(movies))

    print(f"short social text ({len(tweets)} texts, ~{avg_tweet_chars} chars avg): {short['texts_per_second']:,} texts/sec")
    print(f"long documents ({len(movies)} texts, ~{avg_movie_chars} chars avg): {long_docs['texts_per_second']:,} texts/sec")

    output = {
        "experiment": "throughput",
        "date": date.today().isoformat(),
        "environment": environment_info(),
        "note": "single process, single analyzer instance; measure on your own hardware before sizing",
        "short_text": {**short, "avg_chars": avg_tweet_chars, "source": "twitter_samples"},
        "long_documents": {**long_docs, "avg_chars": avg_movie_chars, "source": "movie_reviews"},
    }
    (RESULTS / "throughput.json").write_text(json.dumps(output, indent=2), encoding="utf-8")
    print("wrote results/throughput.json")


if __name__ == "__main__":
    main()
