#!/usr/bin/env python3
"""Regenerate the frozen HMAC golden vectors and TSV conformance input."""

import base64
import hashlib
import json
from pathlib import Path

from sign_request import canonical_string, sign

ROOT = Path(__file__).parent
SECRET = "correct-horse-test-key"

INPUTS = [
    {
        "id": "get-empty",
        "method": "GET",
        "path": "/status",
        "query": "",
        "timestamp": "2025-01-02T03:04:05Z",
        "body": "",
    },
    {
        "id": "post-json-reordered-query",
        "method": "POST",
        "path": "/api/orders",
        "query": "b=two%20words&a=1&a=2",
        "timestamp": "2025-01-02T03:04:06Z",
        "body": '{"item":"book","qty":1}',
    },
    {
        "id": "utf8-query",
        "method": "GET",
        "path": "/api/notes",
        "query": "z=caf%C3%A9&a=one%20two",
        "timestamp": "2025-01-02T03:04:07Z",
        "body": "",
    },
    {
        "id": "unicode-json-body",
        "method": "POST",
        "path": "/api/webhooks",
        "query": "event=payment.completed&region=eu%2Fwest",
        "timestamp": "2025-01-02T03:04:08Z",
        "body": '{"mensaje":"cobro café","amount":42}',
    },
    {
        "id": "empty-and-bare-query-keys",
        "method": "GET",
        "path": "/api/edge",
        "query": "_&%2F&flag&empty=",
        "timestamp": "2025-01-02T03:04:09Z",
        "body": "",
    },
]


def main() -> None:
    vectors = []
    rows = []
    for item in INPUTS:
        body = item["body"].encode("utf-8")
        canonical = canonical_string(item["method"], item["path"], item["query"], item["timestamp"], body)
        signature = sign(SECRET, item["method"], item["path"], item["query"], item["timestamp"], body)
        vectors.append(
            {
                **item,
                "secret": SECRET,
                "bodySha256": hashlib.sha256(body).hexdigest(),
                "canonical": canonical,
                "signature": signature,
            }
        )
        rows.append(
            "\t".join(
                [
                    item["id"],
                    base64.b64encode(SECRET.encode()).decode(),
                    item["method"],
                    base64.b64encode(item["path"].encode()).decode(),
                    base64.b64encode(item["query"].encode()).decode(),
                    item["timestamp"],
                    base64.b64encode(body).decode(),
                    base64.b64encode(canonical.encode()).decode(),
                    signature,
                ]
            )
        )
    payload = {
        "contractVersion": 1,
        "canonicalForm": "METHOD\nPATH\nCANONICAL_QUERY\nTIMESTAMP\nSHA256_HEX(RAW_BODY)",
        "vectors": vectors,
    }
    (ROOT / "golden-vectors.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (ROOT / "cases.tsv").write_text("# id\tsecret_b64\tmethod\tpath_b64\tquery_b64\ttimestamp\tbody_b64\tcanonical_b64\tsignature\n" + "\n".join(rows) + "\n", encoding="utf-8")
    print(f"wrote {len(vectors)} vectors")


if __name__ == "__main__":
    main()
