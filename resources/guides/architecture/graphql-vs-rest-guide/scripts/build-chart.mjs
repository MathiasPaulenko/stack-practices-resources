import { mkdir, readFile, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { renderApqByteChart, renderFanoutChart } from '../chart.mjs';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const resultsDir = path.join(root, 'results');
const result = JSON.parse(await readFile(path.join(resultsDir, 'graphql-vs-rest-measurements.json'), 'utf8'));
await mkdir(resultsDir, { recursive: true });

for (const lang of ['en', 'es']) {
  const suffix = lang === 'es' ? '.es' : '';
  await writeFile(path.join(resultsDir, `graphql-rest-fanout${suffix}.svg`), renderFanoutChart(result, lang, false));
  await writeFile(path.join(resultsDir, `graphql-rest-fanout-mobile${suffix}.svg`), renderFanoutChart(result, lang, true));
  await writeFile(path.join(resultsDir, `graphql-rest-apq-bytes${suffix}.svg`), renderApqByteChart(result, lang, false));
  await writeFile(path.join(resultsDir, `graphql-rest-apq-bytes-mobile${suffix}.svg`), renderApqByteChart(result, lang, true));
}
console.log('wrote fan-out and APQ byte SVG evidence');
