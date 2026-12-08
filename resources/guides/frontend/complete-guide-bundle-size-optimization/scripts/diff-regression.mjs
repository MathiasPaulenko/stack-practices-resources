import { mkdir, readFile, readdir, rm, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import webpack from 'webpack';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const distRoot = path.join(root, 'dist', 'regression');
const resultsDir = path.join(root, 'results');

async function listJsFiles(dir) {
  const files = [];
  async function walk(current) {
    for (const item of await readdir(current, { withFileTypes: true })) {
      const full = path.join(current, item.name);
      if (item.isDirectory()) await walk(full);
      else if (item.name.endsWith('.js')) files.push(full);
    }
  }
  await walk(dir);
  return files.sort();
}

async function outputBytes(dir) {
  let total = 0;
  for (const file of await listJsFiles(dir)) total += (await readFile(file)).length;
  return total;
}

async function buildStats(label) {
  const entry = path.join(root, 'src', 'entries', `regression-${label}.js`);
  const outDir = path.join(distRoot, label);
  await rm(outDir, { recursive: true, force: true });
  const config = {
    mode: 'production',
    context: root,
    entry: { main: entry },
    output: {
      path: outDir,
      filename: 'assets/[name].[contenthash].js',
      chunkFilename: 'assets/[name].[contenthash].js',
      clean: true,
    },
    target: 'web',
    devtool: false,
    optimization: {
      concatenateModules: false,
    },
    stats: 'none',
  };
  const stats = await new Promise((resolve, reject) => {
    webpack(config, (error, result) => {
      if (error) reject(error);
      else if (result?.hasErrors()) reject(new Error(result.toString({ errors: true })));
      else resolve(result);
    });
  });
  const json = stats.toJson({ modules: true, chunks: false, assets: true, entrypoints: true });
  await mkdir(resultsDir, { recursive: true });
  await writeFile(path.join(resultsDir, `regression-${label}.webpack-stats.json`), `${JSON.stringify(json, null, 2)}\n`);
  return { json, bytes: await outputBytes(outDir) };
}

function flattenModules(modules, rows = []) {
  for (const module of modules || []) {
    if (module.modules) flattenModules(module.modules, rows);
    else rows.push(module);
  }
  return rows;
}

function normalizeModuleName(name) {
  return name
    .replace(/^\.\//, '')
    .replace(/^webpack\/runtime\/.*$/, 'webpack/runtime')
    .replace(/^webpack:\/\//, '');
}

function moduleSizes(json) {
  const sizes = new Map();
  for (const module of flattenModules(json.modules)) {
    const name = normalizeModuleName(module.name || 'unknown');
    const size = module.size || 0;
    sizes.set(name, (sizes.get(name) || 0) + size);
  }
  return sizes;
}

async function main() {
  process.stdout.write('building webpack regression before/after\n');
  const before = await buildStats('before');
  const after = await buildStats('after');
  const beforeSizes = moduleSizes(before.json);
  const afterSizes = moduleSizes(after.json);
  const names = new Set([...beforeSizes.keys(), ...afterSizes.keys()]);
  const deltas = [...names].map((name) => ({
    module: name,
    beforeBytes: beforeSizes.get(name) || 0,
    afterBytes: afterSizes.get(name) || 0,
    deltaBytes: (afterSizes.get(name) || 0) - (beforeSizes.get(name) || 0),
  })).sort((a, b) => Math.abs(b.deltaBytes) - Math.abs(a.deltaBytes));

  const payload = {
    methodology: {
      generatedAt: new Date().toISOString(),
      node: process.version,
      caveat: 'webpack stats module sizes are source sizes before final minification; use them to find the offender, then verify the transferred delta on emitted files',
    },
    emittedBytes: {
      before: before.bytes,
      after: after.bytes,
      delta: after.bytes - before.bytes,
    },
    topDeltas: deltas.filter((row) => row.deltaBytes !== 0).slice(0, 20),
  };
  await writeFile(path.join(resultsDir, 'regression-diff.json'), `${JSON.stringify(payload, null, 2)}\n`);
  const lines = [
    `emitted JS: ${before.bytes} -> ${after.bytes} bytes (${after.bytes - before.bytes >= 0 ? '+' : ''}${after.bytes - before.bytes})`,
    '',
    'top module deltas (webpack stats source bytes):',
    ...payload.topDeltas.slice(0, 10).map((row) => `${row.deltaBytes >= 0 ? '+' : ''}${row.deltaBytes}\t${row.module}`),
  ];
  await writeFile(path.join(resultsDir, 'regression-diff-transcript.txt'), `${lines.join('\n')}\n`);
  process.stdout.write('wrote results/regression-diff.json\n');
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
