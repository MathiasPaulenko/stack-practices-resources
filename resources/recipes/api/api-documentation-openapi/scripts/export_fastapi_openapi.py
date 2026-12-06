"""Export the OpenAPI document produced by a small FastAPI application."""
import argparse
import json
from pathlib import Path
from typing import Optional

from fastapi import FastAPI
from pydantic import BaseModel, Field


class BookIn(BaseModel):
    title: str
    subtitle: Optional[str] = None
    isbn: str = Field(pattern=r"^97[89][0-9]{10}$")
    price: float = Field(gt=0)


class Book(BookIn):
    id: str


app = FastAPI(title="Book Catalog API", version="1.4.0")


@app.get("/books", operation_id="listBooks", tags=["books"])
def list_books(page: int = 1, limit: int = 20) -> dict:
    return {"data": [], "page": page, "limit": limit, "total": 0}


@app.post("/books", operation_id="createBook", status_code=201, tags=["books"])
def create_book(book: BookIn) -> Book:
    return Book(id="bk_123", **book.model_dump())


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="results/fastapi-openapi.json")
    args = parser.parse_args()
    schema = app.openapi()
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(schema, indent=2), encoding="utf-8")
    print(f"fastapi={__import__('fastapi').__version__}")
    print(f"openapi_version={schema['openapi']}")
    print(f"wrote={output}")


if __name__ == "__main__":
    main()
