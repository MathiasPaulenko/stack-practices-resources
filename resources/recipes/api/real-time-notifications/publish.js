const [, , target = 'room:orders', ...rest] = process.argv;
const text = rest.join(' ') || 'manual test notification';
const port = process.env.PORT || 18101;

async function main() {
  const response = await fetch(`http://127.0.0.1:${port}/notify`, {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ target, text, type: 'manual' }),
  });
  const body = await response.json();
  if (!response.ok) throw new Error(body.error || `HTTP ${response.status}`);
  console.log(JSON.stringify(body, null, 2));
}

main().catch((error) => {
  console.error(error.message);
  process.exitCode = 1;
});
