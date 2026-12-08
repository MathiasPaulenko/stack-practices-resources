"""Shared helpers for the VADER benchmark lab.

Every script in this folder imports from here so that dataset loading,
preprocessing, classification and metrics stay consistent across experiments.
"""

import random
import re
import string
from pathlib import Path

import nltk
from nltk.corpus import movie_reviews, product_reviews_1, stopwords, twitter_samples
from nltk.stem import WordNetLemmatizer
from nltk.tokenize import word_tokenize

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
DATA = ROOT / "data"

NLTK_PACKAGES = [
    "vader_lexicon",
    "twitter_samples",
    "movie_reviews",
    "product_reviews_1",
    "punkt",
    "punkt_tab",
    "stopwords",
    "wordnet",
]


def ensure_corpora():
    for package in NLTK_PACKAGES:
        nltk.download(package, quiet=True)


def classify(compound, threshold=0.05):
    if compound >= threshold:
        return "positive"
    if compound <= -threshold:
        return "negative"
    return "neutral"


def load_twitter():
    """Binary polarity tweets: 5,000 positive + 5,000 negative, short social text."""
    rows = [(text, "positive") for text in twitter_samples.strings("positive_tweets.json")]
    rows += [(text, "negative") for text in twitter_samples.strings("negative_tweets.json")]
    return rows


def load_movies():
    """Long-form movie reviews: 1,000 positive + 1,000 negative documents."""
    rows = []
    for category in ("pos", "neg"):
        label = "positive" if category == "pos" else "negative"
        for fileid in movie_reviews.fileids(category):
            rows.append((movie_reviews.raw(fileid), label))
    return rows


ANNOTATION_RE = re.compile(r"^\S+\[([+-]?\d)\](?:\[[a-z]\])?(?:\s*,\s*\S+\[([+-]?\d)\](?:\[[a-z]\])?)*##")


def load_product_weak():
    """Weakly labeled product-review sentences (Hu & Liu 2004 corpus).

    Labeling rule: a line is kept only when every feature annotation carries
    the same sign; that sign becomes the weak label. Lines with mixed signs,
    unary-only annotations or no annotation are excluded because sentence-level
    polarity cannot be derived reliably. This is a stress set, not gold data —
    treat its metrics as approximate.
    """
    rows = []
    stats = {"kept": 0, "mixed_or_unary": 0, "unannotated": 0}
    for fileid in product_reviews_1.fileids():
        for line in product_reviews_1.raw(fileid).splitlines():
            line = line.strip()
            if not line or line.startswith("*") or line.startswith("[t]"):
                continue
            if "##" not in line:
                stats["unannotated"] += 1
                continue
            annotations_part, _, text = line.partition("##")
            text = text.strip()
            if not text:
                continue
            signs = []
            for match in re.finditer(r"\[([+-]?\d)\]", annotations_part):
                value = int(match.group(1))
                signs.append(1 if value > 0 else -1 if value < 0 else 0)
            signs = [s for s in signs if s != 0]
            if not signs:
                stats["unannotated"] += 1
                continue
            if len(set(signs)) != 1:
                stats["mixed_or_unary"] += 1
                continue
            rows.append((text, "positive" if signs[0] > 0 else "negative"))
            stats["kept"] += 1
    return rows, stats


_LEMMATIZER = None
_STOPWORDS = None
_PUNCT_TABLE = str.maketrans("", "", string.punctuation)


def preprocess_tutorial(text):
    """The standard tutorial pipeline: lowercase, stopword removal,
    punctuation stripping, lemmatization.

    This is what most NLTK introductions apply before *any* model. It is the
    right preprocessing for bag-of-words classifiers — the experiment measures
    what it does to a lexicon model that reads exactly those cues.
    """
    global _LEMMATIZER, _STOPWORDS
    if _LEMMATIZER is None:
        _LEMMATIZER = WordNetLemmatizer()
        _STOPWORDS = set(stopwords.words("english"))
    tokens = word_tokenize(text.lower())
    tokens = [t for t in tokens if t not in _STOPWORDS]
    tokens = [t.translate(_PUNCT_TABLE) for t in tokens]
    tokens = [_LEMMATIZER.lemmatize(t) for t in tokens if t.strip()]
    return " ".join(tokens)


def metrics(gold, predicted):
    """Accuracy, macro-F1 and coverage for positive/negative gold labels.

    Neutral predictions count as errors (they are still decisions the pipeline
    makes) but coverage reports how often the model commits to a polarity.
    """
    labels = ("positive", "negative")
    correct = sum(1 for g, p in zip(gold, predicted) if g == p)
    total = len(gold)
    f1s = []
    for label in labels:
        tp = sum(1 for g, p in zip(gold, predicted) if g == label and p == label)
        fp = sum(1 for g, p in zip(gold, predicted) if g != label and p == label)
        fn = sum(1 for g, p in zip(gold, predicted) if g == label and p != label)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1s.append(2 * precision * recall / (precision + recall) if precision + recall else 0.0)
    committed = sum(1 for p in predicted if p in labels)
    return {
        "n": total,
        "accuracy": round(correct / total, 4),
        "macro_f1": round(sum(f1s) / len(f1s), 4),
        "coverage": round(committed / total, 4),
    }


def evaluate(rows, sia, preprocess=None, threshold=0.05, aggregation="document"):
    """Score rows of (text, gold label) and return metrics plus raw predictions."""
    gold, predicted, details = [], [], []
    for text, label in rows:
        scored = preprocess(text) if preprocess else text
        if aggregation == "sentence-mean":
            sentences = nltk.sent_tokenize(scored)
            if sentences:
                compound = sum(sia.polarity_scores(s)["compound"] for s in sentences) / len(sentences)
            else:
                compound = 0.0
        else:
            compound = sia.polarity_scores(scored)["compound"]
        gold.append(label)
        predicted.append(classify(compound, threshold))
        details.append(compound)
    return metrics(gold, predicted), gold, predicted, details


def stratified_split(rows, seed=42, ratios=(0.5, 0.25, 0.25)):
    """Deterministic stratified train/validation/test split."""
    rng = random.Random(seed)
    by_label = {}
    for row in rows:
        by_label.setdefault(row[1], []).append(row)
    parts = {"train": [], "validation": [], "test": []}
    for label_rows in by_label.values():
        shuffled = sorted(label_rows, key=lambda r: r[0])
        rng.shuffle(shuffled)
        n = len(shuffled)
        train_end = int(n * ratios[0])
        val_end = train_end + int(n * ratios[1])
        parts["train"] += shuffled[:train_end]
        parts["validation"] += shuffled[train_end:val_end]
        parts["test"] += shuffled[val_end:]
    return parts


def environment_info():
    import platform
    import sys

    return {
        "python": sys.version.split()[0],
        "nltk": nltk.__version__,
        "platform": platform.platform(),
        "processor": platform.processor() or "unknown",
        "cpu_count": __import__("os").cpu_count(),
    }
