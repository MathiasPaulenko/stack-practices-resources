"""Calibrate the VADER compound threshold on labeled data, the way you
would validate any other model.

Protocol: stratified train/validation/test split of twitter_samples
(seed 42, 50/25/25). VADER has no fit step, so train is only used to show
the split is honest; the threshold is selected on validation by macro-F1
(ties broken toward higher coverage) and reported once on test, next to
the default +/-0.05 cutoff.

Writes results/threshold-sweep.json and prints a transcript.
"""

import json
from datetime import date

from nltk.sentiment.vader import SentimentIntensityAnalyzer

from benchlib import (
    RESULTS,
    classify,
    ensure_corpora,
    environment_info,
    load_twitter,
    metrics,
    stratified_split,
)


def score_rows(rows, sia):
    return [(sia.polarity_scores(text)["compound"], label) for text, label in rows]


def evaluate_threshold(scored, threshold):
    gold = [label for _, label in scored]
    predicted = [classify(compound, threshold) for compound, _ in scored]
    return metrics(gold, predicted)


def main():
    ensure_corpora()
    sia = SentimentIntensityAnalyzer()
    rows = load_twitter()
    parts = stratified_split(rows, seed=42)
    print({k: len(v) for k, v in parts.items()})

    validation_scored = score_rows(parts["validation"], sia)
    test_scored = score_rows(parts["test"], sia)

    curve = []
    steps = [i / 100 for i in range(0, 51)]
    for threshold in steps:
        result = evaluate_threshold(validation_scored, threshold)
        curve.append(
            {
                "threshold": round(threshold, 2),
                "macro_f1": result["macro_f1"],
                "accuracy": result["accuracy"],
                "coverage": result["coverage"],
            }
        )

    best = max(curve, key=lambda row: (row["macro_f1"], row["coverage"]))
    chosen = best["threshold"]
    print(f"validation best threshold={chosen:.2f} macroF1={best['macro_f1']:.4f} coverage={best['coverage']:.4f}")

    test_default = evaluate_threshold(test_scored, 0.05)
    test_chosen = evaluate_threshold(test_scored, chosen)
    print(f"test default 0.05: acc={test_default['accuracy']:.4f} macroF1={test_default['macro_f1']:.4f} coverage={test_default['coverage']:.4f}")
    print(f"test chosen {chosen:.2f}: acc={test_chosen['accuracy']:.4f} macroF1={test_chosen['macro_f1']:.4f} coverage={test_chosen['coverage']:.4f}")

    output = {
        "experiment": "threshold-sweep",
        "date": date.today().isoformat(),
        "environment": environment_info(),
        "methodology": {
            "dataset": "twitter_samples",
            "split": "train/validation/test 50/25/25 stratified, seed 42",
            "selection": "symmetric threshold maximizing validation macro-F1, ties toward higher coverage",
            "note": "VADER has no fit step; train split is kept for protocol honesty and lexicon experiments",
        },
        "split_sizes": {k: len(v) for k, v in parts.items()},
        "validation_curve": curve,
        "chosen_threshold": chosen,
        "test": {"default_0.05": test_default, "chosen": test_chosen},
    }
    (RESULTS / "threshold-sweep.json").write_text(json.dumps(output, indent=2), encoding="utf-8")
    print("wrote results/threshold-sweep.json")


if __name__ == "__main__":
    main()
