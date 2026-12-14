import fs from 'node:fs';
import path from 'node:path';

import { artifactHeader, ROOT } from './scenario-utils.mjs';

const surfaceSnapshotPath = path.join(
  ROOT,
  'src',
  '__snapshots__',
  'PriceTag.surface.test.tsx.snap',
);
const fileSnapshotPath = path.join(ROOT, 'src', 'snapshots', 'price-tag.html');

function extractSnapshots(source) {
  const snapshots = new Map();
  const pattern = /exports\[`surface comparison: ([^`]+?) 1`\] = `\n([\s\S]*?)`;\n/g;
  let match;

  while ((match = pattern.exec(source)) !== null) {
    snapshots.set(match[1], match[2].replace(/\n$/, ''));
  }

  return snapshots;
}

function measure(surface, serialized, notes) {
  return {
    surface,
    lines: serialized.split('\n').length,
    bytes: Buffer.byteLength(serialized),
    notes,
    excerpt: serialized.split('\n').slice(0, 8).join('\n'),
  };
}

const snapSource = fs.readFileSync(surfaceSnapshotPath, 'utf8');
const snapshots = extractSnapshots(snapSource);
const fileSnapshot = fs.readFileSync(fileSnapshotPath, 'utf8').trimEnd();

const required = ['document.body', 'container.firstChild', 'asFragment'];
for (const name of required) {
  if (!snapshots.has(name)) {
    throw new Error(`missing surface snapshot: ${name}`);
  }
}

const artifact = {
  ...artifactHeader(),
  methodology: 'Counts are measured from the committed serializer output for the same PriceTag render. Lines and bytes exclude the trailing newline of the serialized payload, not the .snap wrapper.',
  surfaces: [
    measure(
      'document.body',
      snapshots.get('document.body'),
      'Includes the jsdom <body> and Testing Library container <div>; broadest and noisiest surface.',
    ),
    measure(
      'container.firstChild',
      snapshots.get('container.firstChild'),
      'Smallest DOM serializer output here, but it only works when the render has exactly one meaningful root.',
    ),
    measure(
      'asFragment',
      snapshots.get('asFragment'),
      'Adds the DocumentFragment wrapper while representing the complete Testing Library render.',
    ),
    measure(
      'toMatchFileSnapshot(renderToStaticMarkup)',
      fileSnapshot,
      'Keeps raw HTML in a .html file; compact but not pretty-printed by the DOM snapshot serializer.',
    ),
  ],
};

const artifactPath = path.join(ROOT, 'artifacts', 'surface-comparison.json');
fs.mkdirSync(path.dirname(artifactPath), { recursive: true });
fs.writeFileSync(artifactPath, `${JSON.stringify(artifact, null, 2)}\n`, 'utf8');
console.log(`wrote ${path.relative(ROOT, artifactPath)}`);
