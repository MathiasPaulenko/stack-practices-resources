import * as esbuild from 'esbuild';
import { mkdir, rm } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const outdir = path.join(root, 'node_modules', '.lazy-loading-build');

export async function buildExamples() {
  await rm(outdir, { recursive: true, force: true });
  await mkdir(outdir, { recursive: true });
  return esbuild.build({
    entryPoints: {
      component: path.join(root, 'fixtures', 'component-entry.jsx'),
      data: path.join(root, 'fixtures', 'data-entry.jsx'),
    },
    outdir,
    bundle: true,
    splitting: true,
    format: 'esm',
    jsx: 'automatic',
    sourcemap: false,
    minify: true,
    logLevel: 'silent',
  });
}

if (import.meta.url === `file://${process.argv[1]}`) {
  await buildExamples();
}
