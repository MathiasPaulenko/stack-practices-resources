"""Typed structured extraction with the OpenAI Responses API."""
from typing import Any, TypeVar

from openai import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    OpenAI,
    RateLimitError,
)
from pydantic import BaseModel, ConfigDict, Field, ValidationError

DEFAULT_MODEL = "gpt-6.3-astra"
ModelT = TypeVar("ModelT", bound=BaseModel)


class ProductReview(BaseModel):
    """Structured product review extracted from free text."""

    model_config = ConfigDict(extra="forbid")

    rating: int | None = Field(
        ge=1,
        le=5,
        description="Overall rating from 1 to 5, or null when the text does not support one",
    )
    summary: str = Field(max_length=280, description="One-sentence review summary")
    pros: list[str] = Field(max_length=5, description="Concrete positive aspects")
    cons: list[str] = Field(max_length=5, description="Concrete negative aspects")
    would_recommend: bool = Field(description="Whether the reviewer recommends the product")


class StructuredExtractionError(RuntimeError):
    """Structured extraction failed in a way callers can branch on."""

    def __init__(self, kind: str, message: str, *, retryable: bool = False) -> None:
        super().__init__(message)
        self.kind = kind
        self.retryable = retryable


def _find_refusal(response: Any) -> str | None:
    for item in getattr(response, "output", None) or []:
        for part in getattr(item, "content", None) or []:
            if getattr(part, "type", None) == "refusal":
                return getattr(part, "refusal", "The model refused the request")
    return None


def _is_invalid_json(error: ValidationError) -> bool:
    return any(detail.get("type") == "json_invalid" for detail in error.errors())


def _parse_once(
    client: OpenAI,
    input_text: str,
    output_model: type[ModelT],
    *,
    instructions: str,
    model: str,
    max_output_tokens: int,
) -> ModelT:
    try:
        response = client.responses.parse(
            model=model,
            instructions=instructions,
            input=input_text,
            text_format=output_model,
            max_output_tokens=max_output_tokens,
        )
    except ValidationError as exc:
        if _is_invalid_json(exc):
            raise StructuredExtractionError(
                "truncated_output",
                "The model output was not complete JSON; retry with a larger output cap",
                retryable=True,
            ) from exc
        first_error = exc.errors()[0] if exc.errors() else {}
        raise StructuredExtractionError(
            "schema_validation",
            f"Parsed output failed schema validation: {first_error.get('msg', 'unknown validation error')}",
        ) from exc
    except (APITimeoutError, APIConnectionError, RateLimitError) as exc:
        raise StructuredExtractionError(
            "transient_api",
            f"OpenAI request failed after SDK retries: {type(exc).__name__}",
        ) from exc
    except APIStatusError as exc:
        raise StructuredExtractionError(
            "api_error",
            f"OpenAI API returned status {exc.status_code}: {exc.message}",
        ) from exc

    if response.status == "incomplete":
        details = getattr(response, "incomplete_details", None)
        reason = getattr(details, "reason", "unknown")
        raise StructuredExtractionError(
            "incomplete",
            f"Response incomplete: {reason}",
            retryable=reason == "max_output_tokens",
        )

    refusal = _find_refusal(response)
    if refusal is not None:
        raise StructuredExtractionError("refusal", f"Model refused extraction: {refusal}")

    parsed = response.output_parsed
    if parsed is None:
        raise StructuredExtractionError(
            "unparsed",
            "The response did not contain a parsed final answer",
        )
    return parsed


def extract_structured(
    client: OpenAI,
    input_text: str,
    output_model: type[ModelT],
    *,
    instructions: str,
    model: str = DEFAULT_MODEL,
    max_output_tokens: int = 800,
    incomplete_retries: int = 1,
) -> ModelT:
    """Extract a typed object, retrying only truncation caused by output caps."""
    if not input_text.strip():
        raise ValueError("'input_text' must not be empty")
    if max_output_tokens < 1:
        raise ValueError("'max_output_tokens' must be positive")
    if incomplete_retries < 0:
        raise ValueError("'incomplete_retries' must not be negative")

    output_cap = max_output_tokens
    retries_used = 0
    while True:
        try:
            return _parse_once(
                client,
                input_text,
                output_model,
                instructions=instructions,
                model=model,
                max_output_tokens=output_cap,
            )
        except StructuredExtractionError as exc:
            if not exc.retryable or retries_used >= incomplete_retries:
                raise
            retries_used += 1
            output_cap *= 2


def extract_product_review(
    client: OpenAI,
    review_text: str,
    *,
    model: str = DEFAULT_MODEL,
    max_output_tokens: int = 800,
) -> ProductReview:
    """Extract a product review with schema and business constraints."""
    return extract_structured(
        client,
        review_text,
        ProductReview,
        instructions=(
            "Extract the review into the schema. Infer a rating only when the text "
            "gives a clear overall judgment; otherwise return null. Keep the summary "
            "to one sentence and list only concrete pros and cons."
        ),
        model=model,
        max_output_tokens=max_output_tokens,
    )
