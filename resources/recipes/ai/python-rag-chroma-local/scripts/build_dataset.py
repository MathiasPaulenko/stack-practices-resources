"""Build the frozen bilingual retrieval corpus from StackPractices recipes.

The generated JSONL is versioned in this repository. This script documents how the
snapshot was produced; it is not needed to run the evaluation.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

PAIRS = [
    "ai/python-ollama-local-llm",
    "ai/python-llm-eval-ragas-metrics",
    "ai/python-openai-embeddings-cosine",
    "ai/python-vector-database-pinecone",
    "ai/semantic-search",
    "ai/python-langchain-chains-composition",
    "api/api-rate-limiting-redis",
    "authentication/jwt-authentication",
    "authentication/hash-passwords-argon2",
    "api/idempotent-api-endpoints",
    "databases/connect-to-postgresql",
    "databases/optimistic-locking",
    "databases/redis-cache-patterns",
    "databases/sql-index-optimization-analysis",
    "databases/soft-deletes",
    "databases/database-transactions",
    "testing/integration-testing",
    "testing/python-pytest-fixtures-parametrize",
    "testing/measure-test-coverage",
    "caching/redis-distributed-lock",
]


def frontmatter_value(raw: str, key: str) -> str:
    match = re.search(rf'^{key}:\s*["\']?(.*?)["\']?\s*$', raw, re.MULTILINE)
    return match.group(1) if match else ""


def plain_text(markdown: str) -> str:
    body = re.sub(r"\A---\n.*?\n---\n", "", markdown, flags=re.DOTALL)
    body = re.sub(r"```.*?```", " ", body, flags=re.DOTALL)
    body = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", body)
    body = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", body)
    lines = []
    for line in body.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("|"):
            continue
        stripped = re.sub(r"^#{1,6}\s*", "", stripped)
        stripped = re.sub(r"^[-*+]\s+", "", stripped)
        stripped = re.sub(r"^\d+\.\s+", "", stripped)
        stripped = re.sub(r"<[^>]+>", " ", stripped)
        lines.append(stripped)
    return re.sub(r"\s+", " ", " ".join(lines)).strip()


def extract(path: Path, max_chars: int) -> dict[str, str]:
    raw = path.read_text(encoding="utf-8")
    title = frontmatter_value(raw, "title")
    description = frontmatter_value(raw, "description")
    text = f"{title}. {description} {plain_text(raw)}"
    return {
        "title": title,
        "text": re.sub(r"\s+", " ", text).strip()[:max_chars],
    }


def build(web_root: Path, output: Path, max_chars: int) -> None:
    rows = []
    for pair_id in PAIRS:
        for lang, suffix in [("en", ".md"), ("es", ".es.md")]:
            path = web_root / "src" / "content" / "recipes" / f"{pair_id}{suffix}"
            if not path.exists():
                raise FileNotFoundError(path)
            extracted = extract(path, max_chars)
            rows.append(
                {
                    "source_id": f"{pair_id}/{lang}",
                    "pair_id": pair_id,
                    "lang": lang,
                    "title": extracted["title"],
                    "text": extracted["text"],
                }
            )

    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8", newline="\n") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--web-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("data/corpus.jsonl"))
    parser.add_argument("--max-chars", type=int, default=1200)
    args = parser.parse_args()
    build(args.web_root, args.output, args.max_chars)


if __name__ == "__main__":
    main()
