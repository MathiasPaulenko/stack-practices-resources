"""Legacy Chat Completions parsing for existing integrations."""
from openai import OpenAI

from structured_extract import (
    DEFAULT_MODEL,
    ProductReview,
    StructuredExtractionError,
)


def parse_review_legacy(
    client: OpenAI,
    review_text: str,
    *,
    model: str = DEFAULT_MODEL,
) -> ProductReview:
    """Parse a review through the legacy Chat Completions helper."""
    completion = client.beta.chat.completions.parse(
        model=model,
        messages=[
            {
                "role": "system",
                "content": "Extract the review into the schema. Use null for an unsupported rating.",
            },
            {"role": "user", "content": review_text},
        ],
        response_format=ProductReview,
    )
    message = completion.choices[0].message
    if message.refusal:
        raise StructuredExtractionError("refusal", f"Model refused extraction: {message.refusal}")
    if message.parsed is None:
        raise StructuredExtractionError("unparsed", "The completion did not contain a parsed message")
    return message.parsed


def main() -> None:
    review = parse_review_legacy(OpenAI(max_retries=2, timeout=30.0), "Great sound, bulky case.")
    print(review.model_dump())


if __name__ == "__main__":
    main()
