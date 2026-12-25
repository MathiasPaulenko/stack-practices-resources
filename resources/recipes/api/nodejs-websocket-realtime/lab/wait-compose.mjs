const ports = process.argv.slice(2).map(Number).filter(Boolean);
const targets = ports.length ? ports : [19021, 19022];

function delay(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function healthy(port) {
  try {
    const response = await fetch(`http://127.0.0.1:${port}/health`);
    return response.ok;
  } catch {
    return false;
  }
}

const deadline = Date.now() + 30_000;
while (Date.now() < deadline) {
  const states = await Promise.all(targets.map(healthy));
  if (states.every(Boolean)) {
    console.log(`compose targets ready: ${targets.join(", ")}`);
    process.exit(0);
  }
  await delay(250);
}

console.error(`timed out waiting for compose targets: ${targets.join(", ")}`);
process.exit(1);
