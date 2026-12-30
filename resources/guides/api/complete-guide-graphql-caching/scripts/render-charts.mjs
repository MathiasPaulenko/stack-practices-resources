import { readFile, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  renderCacheKeyContractSvg,
  renderCacheMatrixSvg,
  renderInvalidationTimelineSvg,
  renderRequestSequenceSvg,
  renderStampedeSvg,
} from '../src/charts.mjs';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const resultsDir = path.join(root, 'results');

async function readJson(name) {
  return JSON.parse(await readFile(path.join(resultsDir, name), 'utf8'));
}

const matrix = await readJson('cache-matrix.json');
const invalidation = await readJson('invalidation-timeline.json');
const contract = await readJson('cache-key-contract.json');
const stampede = await readJson('stampede-collapse.json');

const outputs = [];
for (const lang of ['en', 'es']) {
  const suffix = lang === 'es' ? '.es' : '';
  for (const mobile of [false, true]) {
    const mobilePart = mobile ? '-mobile' : '';
    outputs.push([
      `graphql-cache-matrix${mobilePart}${suffix}.svg`,
      renderCacheMatrixSvg(matrix, lang, mobile),
    ]);
    outputs.push([
      `graphql-invalidation-timeline${mobilePart}${suffix}.svg`,
      renderInvalidationTimelineSvg(invalidation, lang, mobile),
    ]);
    outputs.push([
      `graphql-cache-key-contract${mobilePart}${suffix}.svg`,
      renderCacheKeyContractSvg(contract, lang, mobile),
    ]);
    outputs.push([
      `graphql-cache-request-sequence${mobilePart}${suffix}.svg`,
      renderRequestSequenceSvg(matrix, lang, mobile),
    ]);
    outputs.push([
      `graphql-cache-stampede${mobilePart}${suffix}.svg`,
      renderStampedeSvg(stampede, lang, mobile),
    ]);
  }
}

await Promise.all(outputs.map(([name, content]) => writeFile(path.join(resultsDir, name), content)));
console.log(`rendered ${outputs.length} SVG files`);
