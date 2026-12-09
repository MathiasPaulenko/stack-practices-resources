# Export broken

## Summary

The export doesn't work for some users. Please fix soon.

## Steps to Reproduce

1. Go to '...'
2. Click export

## Expected Behavior

It should work.

## Actual Behavior

It fails.

## Environment

- Browser: [e.g., Chrome 126]

## Evidence

The server said unauthorized. I pasted the request below:

```http
GET /api/export HTTP/1.1
Cookie: sessionid=abc123def456
Authorization: Bearer faketoken123456789abcdef
```

password = correct-horse-battery-staple

## Additional Context

TODO: ask support which customer saw this.
