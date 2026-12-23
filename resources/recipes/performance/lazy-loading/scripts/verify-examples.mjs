import { readdir, readFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { buildExamples } from './build-examples.mjs';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const outdir = path.join(root, 'node_modules', '.lazy-loading-build');

await buildExamples();

const files = await readdir(outdir);
const scripts = files.filter((file) => file.endsWith('.js'));
if (!scripts.includes('component.js') || !scripts.includes('data.js')) {
  throw new Error(`Missing expected entry bundles: ${scripts.join(', ')}`);
}

const componentBundle = await readFile(path.join(outdir, 'component.js'), 'utf8');
const lazySource = await readFile(path.join(root, 'LazyComponents.jsx'), 'utf8');
const infiniteSource = await readFile(path.join(root, 'use-infinite-list.jsx'), 'utf8');
const nativeSource = await readFile(path.join(root, 'examples', 'native-images.html'), 'utf8');


if (!nativeSource.includes('loading="eager"') || !nativeSource.includes('loading="lazy"')) {
  throw new Error('examples/native-images.html must contain eager and lazy native image examples');
}
if (!nativeSource.includes('fetchpriority="high"')) {
  throw new Error('examples/native-images.html no longer prioritizes its in-viewport hero');
}
if ((nativeSource.match(/width="800" height="450"/g) || []).length !== 2) {
  throw new Error('examples/native-images.html must reserve dimensions on both images');
}

if (!lazySource.includes("lazy(() => import('./HeavyPanel.jsx'))")) {
  throw new Error('LazyComponents.jsx no longer uses a dynamic HeavyPanel import');
}
if (!infiniteSource.includes('initialPageParam: null')) {
  throw new Error('use-infinite-list.jsx is missing initialPageParam');
}
if (!infiniteSource.includes('lastPage.nextCursor ?? undefined')) {
  throw new Error('use-infinite-list.jsx is not using cursor pagination');
}
if (!componentBundle.includes('load-component')) {
  throw new Error('The component bundle does not contain the interaction trigger');
}
if (!scripts.some((file) => file.startsWith('HeavyPanel-') || file.startsWith('chunk-'))) {
  throw new Error(`No lazy chunk emitted: ${scripts.join(', ')}`);
}

console.log(`examples build OK (${scripts.length} JavaScript files)`);
