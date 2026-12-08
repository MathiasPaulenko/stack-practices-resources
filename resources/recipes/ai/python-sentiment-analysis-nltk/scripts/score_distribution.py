"""Measure the compound score distribution on twitter_samples.

Produces results/score-distribution.json: histogram of compound scores
(bin width 0.05) plus shares inside the default and calibrated neutral
bands, the exact-zero spike, and per-class mean compounds. Uses the same
loader as the benchmark so the measurement is consistent with it.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from benchlib import RESULTS, environment_info, load_twitter  # noqa: E402

from nltk.sentiment.vader import SentimentIntensityAnalyzer  # noqa: E402

BIN_WIDTH = 0.05
N_BINS = 40  # covers -1.0 .. +1.0


def main():
    sia = SentimentIntensityAnalyzer()
    rows = load_twitter()
    scored = [(sia.polarity_scores(text)["compound"], gold) for text, gold in rows]

    hist = [0] * N_BINS
    for compound, _ in scored:
        idx = min(int((compound + 1.0) / BIN_WIDTH), N_BINS - 1)
        hist[idx] += 1

    n = len(scored)
    zero = sum(1 for c, _ in scored if c == 0.0)
    in_default = sum(1 for c, _ in scored if abs(c) < 0.05)
    in_chosen = sum(1 for c, _ in scored if abs(c) < 0.01)
    extreme = sum(1 for c, _ in scored if abs(c) >= 0.5)

    by_class = {}
    for gold in ("positive", "negative"):
        cs = [c for c, g in scored if g == gold]
        by_class[gold] = {
            "mean_compound": round(sum(cs) / len(cs), 4),
            "share_opposite_sign": round(
                sum(1 for c in cs if (c < -0.05 if gold == "positive" else c > 0.05)) / len(cs), 4
            ),
        }

    result = {
        "experiment": "compound score distribution, twitter_samples raw text",
        "date": __import__("datetime").date.today().isoformat(),
        "environment": environment_info(),
        "n": n,
        "bin_width": BIN_WIDTH,
        "bin_edges_start": -1.0,
        "histogram": hist,
        "share_exactly_zero": round(zero / n, 4),
        "share_inside_default_band_0.05": round(in_default / n, 4),
        "share_inside_chosen_band_0.01": round(in_chosen / n, 4),
        "share_extreme_abs_gte_0.5": round(extreme / n, 4),
        "by_class": by_class,
    }
    out = RESULTS / "score-distribution.json"
    out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"n={n} zero={zero} ({zero / n:.1%}) inside |c|<0.05: {in_default / n:.1%}")
    print(f"inside |c|<0.01: {in_chosen / n:.1%}  |c|>=0.5: {extreme / n:.1%}")
    print("by_class:", json.dumps(by_class))
    peak = max(hist)
    print(f"histogram peak bin count={peak}; wrote {out.name}")


if __name__ == "__main__":
    main()
