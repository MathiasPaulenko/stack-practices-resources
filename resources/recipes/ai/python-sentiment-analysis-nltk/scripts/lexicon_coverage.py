"""Measure how much of each corpus the VADER lexicon actually covers,
then demonstrate what a domain lexicon update does — on a controlled probe,
not with a vague accuracy claim.

Coverage metric: fraction of alphabetic word tokens that exist in the
VADER lexicon, measured on twitter_samples (in-domain) and on the
product-review corpus (out-of-domain). Everything else is invisible to the
model by construction.

Writes results/lexicon-coverage.json and prints a transcript.
"""

import json
import re
from collections import Counter
from datetime import date

from nltk.corpus import product_reviews_1, stopwords, twitter_samples
from nltk.sentiment.vader import SentimentIntensityAnalyzer
from nltk.tokenize import word_tokenize

from benchlib import RESULTS, ensure_corpora, environment_info

WORD_RE = re.compile(r"^[a-z][a-z'-]*$")

DOMAIN_TERMS = {
    "buggy": -2.0,
    "crash": -2.5,
    "crashes": -2.5,
    "responsive": 1.8,
    "intuitive": 1.9,
    "laggy": -2.2,
}

DOMAIN_PROBES = [
    "The app is buggy and crashes often",
    "The interface is responsive and intuitive",
    "Everything feels laggy since the update",
]


def coverage(texts, lexicon, stopwords_set):
    token_counts = Counter()
    in_lexicon = 0
    total = 0
    content_in_lexicon = 0
    content_total = 0
    for text in texts:
        for token in word_tokenize(text.lower()):
            if not WORD_RE.match(token):
                continue
            total += 1
            token_counts[token] += 1
            hit = token in lexicon
            if hit:
                in_lexicon += 1
            if token not in stopwords_set:
                content_total += 1
                if hit:
                    content_in_lexicon += 1
    return {
        "total_tokens": total,
        "covered_tokens": in_lexicon,
        "coverage": round(in_lexicon / total, 4) if total else 0.0,
        "content_tokens": content_total,
        "covered_content_tokens": content_in_lexicon,
        "content_coverage": round(content_in_lexicon / content_total, 4) if content_total else 0.0,
        "token_counts": token_counts,
    }


def product_texts():
    for fileid in product_reviews_1.fileids():
        for line in product_reviews_1.raw(fileid).splitlines():
            line = line.strip()
            if "##" in line:
                yield line.partition("##")[2].strip()
            elif line and not line.startswith(("*", "[t]")):
                yield line


def main():
    ensure_corpora()
    sia = SentimentIntensityAnalyzer()
    lexicon = sia.lexicon

    tweets = list(twitter_samples.strings("positive_tweets.json")) + list(
        twitter_samples.strings("negative_tweets.json")
    )
    stopwords_set = set(stopwords.words("english"))
    twitter_cov = coverage(tweets, lexicon, stopwords_set)
    product_cov = coverage(list(product_texts()), lexicon, stopwords_set)

    print(f"twitter_samples coverage: all tokens {twitter_cov['coverage']:.4f}, content words {twitter_cov['content_coverage']:.4f} ({twitter_cov['covered_content_tokens']}/{twitter_cov['content_tokens']})")
    print(f"product reviews coverage: all tokens {product_cov['coverage']:.4f}, content words {product_cov['content_coverage']:.4f} ({product_cov['covered_content_tokens']}/{product_cov['content_tokens']})")

    twitter_oov = [w for w, _ in twitter_cov["token_counts"].most_common() if w not in lexicon and w not in stopwords_set][:15]
    product_oov = [w for w, _ in product_cov["token_counts"].most_common() if w not in lexicon and w not in stopwords_set][:15]
    print(f"top out-of-lexicon twitter tokens: {twitter_oov}")
    print(f"top out-of-lexicon product tokens: {product_oov}")

    print("\ndomain lexicon before/after (controlled probe):")
    probe_rows = []
    for text in DOMAIN_PROBES:
        before = sia.polarity_scores(text)
        sia.lexicon.update(DOMAIN_TERMS)
        after = sia.polarity_scores(text)
        for term in DOMAIN_TERMS:
            sia.lexicon.pop(term, None)
        # also load a fresh analyzer copy semantics: lexicon is shared, so restore explicitly
        probe_rows.append(
            {
                "text": text,
                "before_compound": before["compound"],
                "after_compound": after["compound"],
            }
        )
        print(f"  {before['compound']:+.4f} -> {after['compound']:+.4f} | {text}")

    output = {
        "experiment": "lexicon-coverage",
        "date": date.today().isoformat(),
        "environment": environment_info(),
        "metric": "fraction of alphabetic tokens present in the VADER lexicon; content_coverage excludes english stopwords",
        "twitter_samples": {k: v for k, v in twitter_cov.items() if k != "token_counts"},
        "product_reviews": {k: v for k, v in product_cov.items() if k != "token_counts"},
        "top_out_of_lexicon": {"twitter": twitter_oov, "product": product_oov},
        "domain_terms": DOMAIN_TERMS,
        "domain_probe": probe_rows,
    }
    (RESULTS / "lexicon-coverage.json").write_text(json.dumps(output, indent=2), encoding="utf-8")
    print("wrote results/lexicon-coverage.json")


if __name__ == "__main__":
    main()
