const port = process.env.PORT ?? 4000;

try {
  const response = await fetch(`http://127.0.0.1:${port}/`, {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ query: '{ __typename }' }),
  });
  process.exit(response.ok ? 0 : 1);
} catch {
  process.exit(1);
}
