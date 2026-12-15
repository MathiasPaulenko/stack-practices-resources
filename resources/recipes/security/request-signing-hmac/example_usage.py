from datetime import datetime, timezone

from hmac_core import headers_for, verify

body = b'{"item":"book","qty":1}'
headers = headers_for(
    "correct-horse-test-key",
    "POST",
    "/api/orders",
    "b=two%20words&a=1&a=2",
    body,
    timestamp="2025-01-02T03:04:06Z",
)
print(headers)

received_query = "a=2&a=1&b=two%20words"
now = datetime(2025, 1, 2, 3, 4, 6, tzinfo=timezone.utc)
print(
    verify(
        "correct-horse-test-key",
        "POST",
        "/api/orders",
        received_query,
        headers["X-Request-Timestamp"],
        body,
        headers["X-Request-Signature"],
        now=now,
    )
)
