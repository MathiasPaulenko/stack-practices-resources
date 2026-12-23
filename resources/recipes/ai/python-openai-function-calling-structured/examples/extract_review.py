"""Runnable example for extracting a typed product review."""
from openai import OpenAI

from structured_extract import extract_product_review

SAMPLE_REVIEW = (
    "The headphones sound great and the battery lasts two work weeks. "
    "The case is bulky, but I would still recommend them."
)


def build_client() -> OpenAI:
    """Create the API client used by the example."""
    return OpenAI(max_retries=2, timeout=30.0)


def main() -> None:
    review = extract_product_review(build_client(), SAMPLE_REVIEW)
    print(f"Rating: {review.rating}/5")
    print(f"Summary: {review.summary}")
    print(f"Pros: {', '.join(review.pros)}")
    print(f"Cons: {', '.join(review.cons)}")
    print(f"Recommended: {review.would_recommend}")


if __name__ == "__main__":
    main()
