"""Score the probe set and build the failure atlas.

The probe set (data/probes.csv) is hand-labeled and small on purpose: every
row targets one specific behavior — negation, intensifiers, casing,
punctuation, emoticons, unicode emoji, hashtags, sarcasm, aspect mixing,
domain slang, edge cases. Small enough to read end to end, specific enough
to show exactly where the baseline breaks.

Writes results/failure-atlas.json and results/failure-atlas.csv.
"""

import csv
import json
from datetime import date

from nltk.sentiment.vader import SentimentIntensityAnalyzer

from benchlib import DATA, RESULTS, classify, ensure_corpora, environment_info


def main():
    ensure_corpora()
    sia = SentimentIntensityAnalyzer()

    with open(DATA / "probes.csv", newline="", encoding="utf-8") as handle:
        probes = list(csv.DictReader(handle))

    rows = []
    misses = 0
    for probe in probes:
        scores = sia.polarity_scores(probe["text"])
        predicted = classify(scores["compound"])
        expected = probe["expected"]
        correct = predicted == expected
        misses += 0 if correct else 1
        rows.append(
            {
                "category": probe["category"],
                "text": probe["text"],
                "expected": expected,
                "predicted": predicted,
                "compound": scores["compound"],
                "pos": scores["pos"],
                "neu": scores["neu"],
                "neg": scores["neg"],
                "correct": correct,
                "why_it_matters": probe["why_it_matters"],
            }
        )
        mark = "ok  " if correct else "MISS"
        print(f"{mark} {probe['category']:24s} expected={expected:8s} got={predicted:8s} compound={scores['compound']:+.4f} | {probe['text'][:60]}")

    print(f"\n{len(rows) - misses}/{len(rows)} correct, {misses} misses")

    RESULTS.mkdir(exist_ok=True)
    output = {
        "experiment": "failure-atlas",
        "date": date.today().isoformat(),
        "environment": environment_info(),
        "threshold": 0.05,
        "correct": len(rows) - misses,
        "total": len(rows),
        "rows": rows,
    }
    (RESULTS / "failure-atlas.json").write_text(json.dumps(output, indent=2, ensure_ascii=False), encoding="utf-8")

    fieldnames = ["category", "text", "expected", "predicted", "compound", "pos", "neu", "neg", "correct", "why_it_matters"]
    with open(RESULTS / "failure-atlas.csv", "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    print("wrote results/failure-atlas.json and results/failure-atlas.csv")


if __name__ == "__main__":
    main()
