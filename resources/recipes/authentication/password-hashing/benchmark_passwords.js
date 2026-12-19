const fs = require('node:fs');
const { performance } = require('node:perf_hooks');
const bcrypt = require('bcrypt');
const argon2 = require('argon2');
const crypto = require('node:crypto');
const { promisify } = require('node:util');

const pbkdf2 = promisify(crypto.pbkdf2);
const PASSWORD = 'supersecret-benchmark-input';
const PROFILES = {
  bcrypt: {
    cost10: { cost: 10 },
    cost12: { cost: 12 },
    cost14: { cost: 14 },
  },
  argon2id: {
    'owasp-minimum': { memoryCost: 19456, timeCost: 2, parallelism: 1 },
    'rfc-low-memory': { memoryCost: 65536, timeCost: 3, parallelism: 4 },
    'single-lane-64mib': { memoryCost: 65536, timeCost: 3, parallelism: 1 },
  },
  pbkdf2: {
    '210k': { iterations: 210000 },
    'owasp-fips': { iterations: 600000 },
    '1m': { iterations: 1000000 },
  },
};

function optionValue(name) {
  const index = process.argv.indexOf(`--${name}`);
  return index === -1 ? undefined : process.argv[index + 1];
}

async function benchOnce(algorithm, profile) {
  const start = performance.now();
  if (algorithm === 'bcrypt') {
    await bcrypt.hash(PASSWORD, profile.cost);
  } else if (algorithm === 'argon2id') {
    await argon2.hash(PASSWORD, { type: argon2.argon2id, hashLength: 32, saltLength: 16, ...profile });
  } else if (algorithm === 'pbkdf2') {
    await pbkdf2(PASSWORD, Buffer.from('benchmark-fixed-salt'), profile.iterations, 32, 'sha256');
  } else {
    throw new Error(`unknown algorithm: ${algorithm}`);
  }
  return performance.now() - start;
}

function percentile(values, fraction) {
  const ordered = [...values].sort((a, b) => a - b);
  const index = Math.max(0, Math.min(ordered.length - 1, Math.round((ordered.length - 1) * fraction)));
  return ordered[index];
}

function round(value) {
  return Math.round(value * 1000) / 1000;
}

async function main() {
  const algorithm = optionValue('algorithm');
  const profileName = optionValue('profile');
  const runs = Number(optionValue('runs') || 5);
  const warmup = Number(optionValue('warmup') || 1);
  const output = optionValue('output');
  const profile = PROFILES[algorithm]?.[profileName];
  if (!profile || !output) {
    throw new Error('usage: node benchmark_passwords.js --algorithm <name> --profile <name> --runs <n> --warmup <n> --output <file>');
  }

  for (let index = 0; index < warmup; index += 1) await benchOnce(algorithm, profile);
  const rawSamples = [];
  for (let index = 0; index < runs; index += 1) rawSamples.push(await benchOnce(algorithm, profile));
  const samples = [...rawSamples].sort((a, b) => a - b);
  const median = samples.length % 2 === 1
    ? samples[(samples.length - 1) / 2]
    : (samples[samples.length / 2 - 1] + samples[samples.length / 2]) / 2;

  const row = {
    language: 'nodejs',
    algorithm,
    profile: profileName,
    parameters: profile,
    runs,
    warmup,
    median_ms: round(median),
    p95_ms: round(percentile(samples, 0.95)),
    samples_ms: rawSamples.map(round),
    min_ms: round(samples[0]),
    max_ms: round(samples[samples.length - 1]),
  };
  fs.writeFileSync(output, `${JSON.stringify(row)}\n`, 'utf8');
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
