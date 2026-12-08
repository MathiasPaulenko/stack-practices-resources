"""Batch-score a CSV of reviews the way production data actually arrives:
mixed encodings, empty rows, missing text, commas inside fields.

Reads data/reviews.csv (included, so the example runs with zero setup),
writes results/scored-reviews.csv with every original column plus the four
VADER scores, a label, and an error flag. Rows stream one at a time — the
file is never loaded whole — and one bad row never kills the batch.
"""

import csv
import sys

from nltk.sentiment.vader import SentimentIntensityAnalyzer

from benchlib import DATA, RESULTS, classify, ensure_corpora


def score_csv(input_path, output_path, text_column="text", threshold=0.05):
    sia = SentimentIntensityAnalyzer()
    stats = {"scored": 0, "empty": 0, "errors": 0}

    with open(input_path, newline="", encoding="utf-8") as infile, open(
        output_path, "w", newline="", encoding="utf-8"
    ) as outfile:
        reader = csv.DictReader(infile)
        extra = ["compound", "pos", "neu", "neg", "sentiment", "score_error"]
        writer = csv.DictWriter(outfile, fieldnames=list(reader.fieldnames) + extra)
        writer.writeheader()

        for row in reader:
            text = (row.get(text_column) or "").strip()
            if not text:
                row.update({"compound": "", "pos": "", "neu": "", "neg": "", "sentiment": "", "score_error": "empty_text"})
                stats["empty"] += 1
            else:
                try:
                    scores = sia.polarity_scores(text)
                    row.update(
                        {
                            "compound": scores["compound"],
                            "pos": scores["pos"],
                            "neu": scores["neu"],
                            "neg": scores["neg"],
                            "sentiment": classify(scores["compound"], threshold),
                            "score_error": "",
                        }
                    )
                    stats["scored"] += 1
                except Exception as exc:  # one bad row must not kill the batch
                    row.update({"compound": "", "pos": "", "neu": "", "neg": "", "sentiment": "", "score_error": type(exc).__name__})
                    stats["errors"] += 1
            writer.writerow(row)

    return stats


def main():
    ensure_corpora()
    RESULTS.mkdir(exist_ok=True)
    input_path = DATA / "reviews.csv"
    output_path = RESULTS / "scored-reviews.csv"
    stats = score_csv(input_path, output_path)
    print(f"scored={stats['scored']} empty={stats['empty']} errors={stats['errors']}")
    print(f"wrote {output_path.relative_to(RESULTS.parent)}")

    with open(output_path, newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            label = row["sentiment"] or f"({row['score_error']})"
            print(f"  {label:12s} {row['compound'] or '-':>8s} | {row['text'][:58]}")


if __name__ == "__main__":
    sys.exit(main())
