"""The five-minute baseline: install, download the lexicon, score, classify.

This is intentionally minimal. Everything after this point in the recipe is
about whether you should trust what you just ran.
"""

import nltk

nltk.download("vader_lexicon", quiet=True)

from nltk.sentiment.vader import SentimentIntensityAnalyzer

sia = SentimentIntensityAnalyzer()

score = sia.polarity_scores("I love this product, it works great!")
print(score)
# {'neg': 0.0, 'neu': 0.318, 'pos': 0.682, 'compound': 0.8622}


def classify(text, threshold=0.05):
    compound = sia.polarity_scores(text)["compound"]
    if compound >= threshold:
        return "positive"
    if compound <= -threshold:
        return "negative"
    return "neutral"


for text in [
    "Great service and fast delivery!",
    "The package arrived broken.",
    "It was okay, nothing special.",
]:
    print(f"{classify(text):10s} | {text}")
