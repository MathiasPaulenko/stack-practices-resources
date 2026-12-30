import { readFile, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { evaluateEvidence } from '../src/oracles.mjs';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const resultsDir = path.join(root, 'results');

async function readJson(name) {
  return JSON.parse(await readFile(path.join(resultsDir, name), 'utf8'));
}

const evidence = {
  matrix: await readJson('cache-matrix.json'),
  edgeTranscript: await readJson('edge-http-transcript.json'),
  invalidation: await readJson('invalidation-timeline.json'),
  stampede: await readJson('stampede-collapse.json'),
  keyspace: await readJson('redis-keyspace.json'),
  security: await readJson('security-isolation.json'),
};
const checks = evaluateEvidence(evidence);
const report = {
  measuredAt: evidence.matrix.measuredAt,
  passed: checks.every((check) => check.passed),
  checks,
};

await writeFile(path.join(resultsDir, 'oracle-results.json'), `${JSON.stringify(report, null, 2)}\n`);
for (const check of checks) {
  console.log(`${check.passed ? 'PASS' : 'FAIL'} ${check.id}: ${check.detail}`);
}

if (!report.passed) {
  process.exit(1);
}
