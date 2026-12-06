"""Generate versioned OpenAPI fixtures for the toolchain matrix."""
from copy import deepcopy
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures"


def base_spec():
    problem = {
        "type": "object",
        "required": ["type", "title", "status"],
        "properties": {
            "type": {"type": "string", "format": "uri"},
            "title": {"type": "string"},
            "status": {"type": "integer"},
            "detail": {"type": "string"},
        },
    }
    return {
        "info": {
            "title": "Book Catalog API",
            "version": "1.4.0",
            "description": "Small API with auth, RFC 7807 errors, pagination, files, polymorphism, deprecation and nullable fields.",
            "contact": {"name": "StackPractices fixture", "url": "https://stackpractices.com"},
            "license": {"name": "MIT", "identifier": "MIT"},
        },
        "servers": [{"url": "https://api.example.com/v1"}],
        "tags": [{"name": "books"}, {"name": "files"}],
        "paths": {
            "/books": {
                "get": {
                    "operationId": "listBooks",
                    "summary": "List books",
                    "description": "Returns one page of catalog books.",
                    "tags": ["books"],
                    "parameters": [
                        {"name": "page", "in": "query", "schema": {"type": "integer", "minimum": 1, "default": 1}},
                        {"name": "limit", "in": "query", "schema": {"type": "integer", "minimum": 1, "maximum": 100, "default": 20}},
                    ],
                    "responses": {
                        "200": {"description": "A page of books", "content": {"application/json": {"schema": {"$ref": "#/components/schemas/BookPage"}}}},
                        "401": {"$ref": "#/components/responses/Unauthorized"},
                    },
                },
                "post": {
                    "operationId": "createBook",
                    "summary": "Create a book",
                    "description": "Creates a catalog book.",
                    "tags": ["books"],
                    "security": [{"BearerAuth": []}],
                    "requestBody": {"required": True, "content": {"application/json": {"schema": {"$ref": "#/components/schemas/BookInput"}}}},
                    "responses": {
                        "201": {"description": "Book created", "content": {"application/json": {"schema": {"$ref": "#/components/schemas/Book"}}}},
                        "409": {"$ref": "#/components/responses/Conflict"},
                    },
                },
            },
            "/books/{id}": {
                "get": {
                    "operationId": "getBook",
                    "summary": "Get a deprecated book lookup",
                    "tags": ["books"],
                    "deprecated": True,
                    "description": "Use `/v2/publications/{id}` after the sunset date. The API sends Deprecation and Sunset headers.",
                    "parameters": [{"name": "id", "in": "path", "required": True, "schema": {"type": "string"}}],
                    "responses": {
                        "200": {"description": "Book found", "content": {"application/json": {"schema": {"$ref": "#/components/schemas/Book"}}}},
                        "404": {"$ref": "#/components/responses/NotFound"},
                    },
                }
            },
            "/books/{id}/cover": {
                "parameters": [{"name": "id", "in": "path", "required": True, "schema": {"type": "string"}}],
                "put": {
                    "operationId": "uploadCover",
                    "summary": "Upload a cover",
                    "description": "Stores a binary cover image for a book.",
                    "tags": ["files"],
                    "security": [{"ApiKeyAuth": []}],
                    "requestBody": {"required": True, "content": {"multipart/form-data": {"schema": {"type": "object", "required": ["cover"], "properties": {"cover": {"x_binary": True, "maxLength": 10485760}}}}}},
                    "responses": {"204": {"description": "Cover stored"}},
                },
                "get": {
                    "operationId": "downloadCover",
                    "summary": "Download a cover",
                    "description": "Returns the binary cover image for a book.",
                    "tags": ["files"],
                    "responses": {"200": {"description": "Cover image", "content": {"application/octet-stream": {"schema": {"x_binary": True}}}}},
                },
            },
        },
        "components": {
            "securitySchemes": {
                "BearerAuth": {"type": "http", "scheme": "bearer", "bearerFormat": "JWT"},
                "ApiKeyAuth": {"type": "apiKey", "in": "header", "name": "X-API-Key"},
            },
            "responses": {
                "Unauthorized": {"description": "Authentication failed", "content": {"application/problem+json": {"schema": {"$ref": "#/components/schemas/Problem"}}}},
                "NotFound": {"description": "Resource not found", "content": {"application/problem+json": {"schema": {"$ref": "#/components/schemas/Problem"}}}},
                "Conflict": {"description": "Conflicting resource", "content": {"application/problem+json": {"schema": {"$ref": "#/components/schemas/Problem"}}}},
            },
            "schemas": {
                "Problem": problem,
                "Book": {
                    "type": "object",
                    "required": ["id", "title", "isbn", "price", "format"],
                    "properties": {
                        "id": {"type": "string", "example": "bk_123"},
                        "title": {"type": "string", "example": "The Pragmatic Programmer"},
                        "subtitle": {"x_nullable": "string"},
                        "isbn": {"type": "string", "pattern": "^97[89][0-9]{10}$"},
                        "price": {"type": "number", "minimum": 0, "exclusiveMinimum": True},
                        "format": {"$ref": "#/components/schemas/PublicationFormat"},
                    },
                },
                "BookInput": {
                    "type": "object",
                    "required": ["title", "isbn", "price", "format"],
                    "properties": {
                        "title": {"type": "string"},
                        "subtitle": {"x_nullable": "string"},
                        "isbn": {"type": "string", "pattern": "^97[89][0-9]{10}$"},
                        "price": {"type": "number", "minimum": 0, "exclusiveMinimum": True},
                        "format": {"$ref": "#/components/schemas/PublicationFormat"},
                    },
                },
                "BookPage": {
                    "type": "object",
                    "required": ["data", "page", "limit", "total"],
                    "properties": {
                        "data": {"type": "array", "items": {"$ref": "#/components/schemas/Book"}},
                        "page": {"type": "integer", "minimum": 1},
                        "limit": {"type": "integer", "minimum": 1, "maximum": 100},
                        "total": {"type": "integer", "minimum": 0},
                    },
                },
                "PublicationFormat": {
                    "type": "object",
                    "required": ["kind"],
                    "discriminator": {"propertyName": "kind", "mapping": {"print": "#/components/schemas/PrintFormat", "ebook": "#/components/schemas/EbookFormat"}},
                    "oneOf": [{"$ref": "#/components/schemas/PrintFormat"}, {"$ref": "#/components/schemas/EbookFormat"}],
                },
                "PrintFormat": {"type": "object", "required": ["kind", "pages"], "properties": {"kind": {"type": "string", "enum": ["print"]}, "pages": {"type": "integer", "minimum": 1}}},
                "EbookFormat": {"type": "object", "required": ["kind", "drm"], "properties": {"kind": {"type": "string", "enum": ["ebook"]}, "drm": {"type": "boolean"}}},
                "InventoryEvent": {"type": "object", "required": ["bookId", "delta"], "properties": {"bookId": {"type": "string"}, "delta": {"type": "integer"}, "reason": {"x_nullable": "string"}}},
            },
        },
    }


def materialize(node, version):
    if isinstance(node, dict):
        out = {}
        for key, value in node.items():
            if key == "x_nullable":
                if version == "3.0":
                    out["type"] = value
                    out["nullable"] = True
                else:
                    out["type"] = [value, "null"]
            elif key == "x_binary":
                if version == "3.0":
                    out.update({"type": "string", "format": "binary"})
                else:
                    out.update({"type": "string", "contentEncoding": "binary"})
            elif key == "exclusiveMinimum" and version != "3.0" and value is True:
                out[key] = 0
            else:
                out[key] = materialize(value, version)
        return out
    if isinstance(node, list):
        return [materialize(item, version) for item in node]
    return node


def spec_for(version):
    spec = materialize(base_spec(), version)
    if version == "3.0":
        spec["info"]["license"].pop("identifier", None)
    spec = {"openapi": {"3.0": "3.0.3", "3.1": "3.1.1", "3.2": "3.2.0"}[version], **spec}
    if version == "3.2":
        spec["$self"] = "https://api.example.com/openapi/v1/openapi.yaml"
        spec["tags"] = [
            {"name": "catalog", "summary": "Catalog", "kind": "nav"},
            {"name": "books", "parent": "catalog", "kind": "nav"},
            {"name": "files", "parent": "catalog", "kind": "nav"},
        ]
        spec["paths"]["/search"] = {
            "query": {
                "operationId": "queryBooks",
                "summary": "Query books with a request body",
                "description": "Uses the OpenAPI 3.2 QUERY operation for safe complex search.",
                "tags": ["books"],
                "requestBody": {"required": True, "content": {"application/json": {"schema": {"type": "object", "properties": {"filter": {"type": "string"}}}}}},
                "responses": {"200": {"description": "Search results", "content": {"application/json": {"schema": {"$ref": "#/components/schemas/BookPage"}}}}},
            }
        }
        spec["paths"]["/inventory-events"] = {
            "get": {
                "operationId": "streamInventoryEvents",
                "summary": "Stream inventory events",
                "description": "Streams inventory events as server-sent events.",
                "tags": ["books"],
                "responses": {"200": {"description": "Inventory event stream", "content": {"text/event-stream": {"itemSchema": {"$ref": "#/components/schemas/InventoryEvent"}}}}},
            }
        }
    return spec


def make_v1(spec):
    v1 = deepcopy(spec)
    ebook = v1["components"]["schemas"]["EbookFormat"]
    ebook["properties"]["format"] = {"type": "string", "enum": ["epub", "pdf"]}
    ebook["required"].append("format")
    for schema_name in ("Book", "BookInput"):
        schema = v1["components"]["schemas"][schema_name]
        schema["properties"]["class"] = {"type": "string", "description": "Legacy shelf classification; intentionally uses a reserved word in several client languages."}
    return v1


def make_v2(spec):
    v2 = deepcopy(spec)
    v2["info"]["version"] = "2.0.0"
    v2["paths"]["/books/{id}"]["get"]["operationId"] = "retrieveBook"
    v2["paths"]["/publications/{id}"] = {
        "get": {
            "operationId": "getPublication",
            "summary": "Get a publication",
            "description": "New v2 replacement for the deprecated book lookup.",
            "tags": ["books"],
            "parameters": [{"name": "id", "in": "path", "required": True, "schema": {"type": "string"}}],
            "responses": {
                "200": {"description": "Publication found", "content": {"application/json": {"schema": {"$ref": "#/components/schemas/Book"}}}},
                "404": {"$ref": "#/components/responses/NotFound"},
            },
        }
    }
    ebook = v2["components"]["schemas"]["EbookFormat"]
    ebook["properties"]["format"] = {"type": "string", "enum": ["epub", "pdf", "audiobook"]}
    ebook["required"].append("format")
    for schema_name in ("Book", "BookInput"):
        schema = v2["components"]["schemas"][schema_name]
        schema["properties"]["isbn13"] = schema["properties"].pop("isbn")
        schema["required"] = ["isbn13" if item == "isbn" else item for item in schema["required"]]
        schema["properties"]["price"] = {"type": "string", "format": "decimal", "example": "42.50"}
        schema["properties"]["subtitle"] = {"type": "string", "default": ""}
        schema["properties"]["collection"] = {"type": "string", "description": "Replacement for the reserved legacy field named class."}
    return v2


def dump(name, data):
    (FIXTURES / name).write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=110), encoding="utf-8")


def main():
    FIXTURES.mkdir(parents=True, exist_ok=True)
    for version in ("3.0", "3.1", "3.2"):
        spec = spec_for(version)
        dump(f"openapi-{version}.yaml", spec)
        if version == "3.1":
            dump("book-api-v1.yaml", make_v1(spec))
            dump("book-api-v2.yaml", make_v2(spec))
    print("generated", len(list(FIXTURES.glob('*.yaml'))), "fixtures")


if __name__ == "__main__":
    main()
