import { constants, brotliCompressSync, gzipSync } from 'node:zlib';
import { mkdir, readFile, readdir, rm, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import webpack from 'webpack';
import { build as viteBuild } from 'vite';
import { rollup } from 'rollup';
import commonjs from '@rollup/plugin-commonjs';
import { nodeResolve } from '@rollup/plugin-node-resolve';
import terser from '@rollup/plugin-terser';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const distRoot = path.join(root, 'dist', 'matrix');
const resultsDir = path.join(root, 'results');

const scenarios = [
  { id: 'baseline-static', entry: 'baseline.js', group: 'core' },
  { id: 'dependency-swap', entry: 'swap.js', group: 'core' },
  { id: 'route-split', entry: 'route-split.js', group: 'core' },
  { id: 'route-split-swap', entry: 'route-split-swap.js', group: 'core' },
  { id: 'route-split-swap-vendor', entry: 'route-split-swap.js', group: 'core', vendor: true },
  { id: 'split-1', entry: 'split-1.js', group: 'granularity' },
  { id: 'split-8', entry: 'split-8.js', group: 'granularity' },
  { id: 'split-40', entry: 'split-40.js', group: 'granularity' },
  { id: 'duplicate-date-fns', entry: 'duplicate-date-fns.js', group: 'dependencies' },
  { id: 'dedupe-date-fns', entry: 'dedupe-date-fns.js', group: 'dependencies' },
  { id: 'tree-unmarked', entry: 'tree-unmarked.js', group: 'tree-shaking' },
  { id: 'tree-pure', entry: 'tree-pure.js', group: 'tree-shaking' },
  { id: 'tree-side-effect', entry: 'tree-side-effect.js', group: 'tree-shaking' },
  { id: 'polyfill-none', entry: 'polyfill-none.js', group: 'polyfills' },
  { id: 'polyfill-targeted', entry: 'polyfill-targeted.js', group: 'polyfills' },
  { id: 'polyfill-stable', entry: 'polyfill-stable.js', group: 'polyfills' },
];

const bundlers = ['webpack', 'vite', 'rollup'];

function entryPath(entry) {
  return path.join(root, 'src', 'entries', entry);
}

function outDirFor(bundler, scenario) {
  return path.join(distRoot, bundler, scenario);
}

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

function sizeProfile(buffer) {
  return {
    bytes: buffer.length,
    gzipBytes: gzipSync(buffer, { level: 9 }).length,
    brotliBytes: brotliCompressSync(buffer, {
      params: { [constants.BROTLI_PARAM_QUALITY]: 11 },
    }).length,
  };
}

async function measureOutput(dir, initialNames) {
  const rows = [];
  for (const file of await listJsFiles(dir)) {
    const rel = path.relative(dir, file).replaceAll(path.sep, '/');
    const profile = sizeProfile(await readFile(file));
    rows.push({ file: rel, initial: initialNames.has(rel), ...profile });
  }
  const sum = (key, initialOnly = false) => rows
    .filter((row) => !initialOnly || row.initial)
    .reduce((total, row) => total + row[key], 0);

  return {
    files: rows,
    jsFiles: rows.length,
    initialFiles: rows.filter((row) => row.initial).length,
    totalBytes: sum('bytes'),
    gzipBytes: sum('gzipBytes'),
    brotliBytes: sum('brotliBytes'),
    initialBytes: sum('bytes', true),
    gzipInitialBytes: sum('gzipBytes', true),
    brotliInitialBytes: sum('brotliBytes', true),
    lazyBytes: sum('bytes') - sum('bytes', true),
  };
}

function manualChunks(vendor) {
  if (!vendor) return undefined;
  return (id) => (id.includes('node_modules') ? 'vendor' : undefined);
}

async function buildWebpack(scenario) {
  const outDir = outDirFor('webpack', scenario.id);
  await rm(outDir, { recursive: true, force: true });
  const started = performance.now();
  const config = {
    mode: 'production',
    context: root,
    entry: { main: entryPath(scenario.entry) },
    output: {
      path: outDir,
      filename: 'assets/[name].[contenthash].js',
      chunkFilename: 'assets/[name].[contenthash].js',
      clean: true,
    },
    target: 'web',
    devtool: false,
    optimization: scenario.vendor
      ? {
          runtimeChunk: 'single',
          splitChunks: {
            chunks: 'all',
            cacheGroups: {
              vendor: {
                test: /[\\/]node_modules[\\/]/,
                name: 'vendor',
                chunks: 'all',
                enforce: true,
              },
            },
          },
        }
      : undefined,
    stats: 'none',
  };

  const stats = await new Promise((resolve, reject) => {
    webpack(config, (error, result) => {
      if (error) reject(error);
      else if (result?.hasErrors()) reject(new Error(result.toString({ errors: true })));
      else resolve(result);
    });
  });

  const json = stats.toJson({ assets: true, entrypoints: true, chunks: false, modules: false });
  const initial = new Set();
  const entryAssets = json.entrypoints?.main?.assets || [];
  for (const asset of entryAssets) {
    const name = typeof asset === 'string' ? asset : asset.name;
    if (name?.endsWith('.js')) initial.add(name);
  }
  if (initial.size === 0) {
    for (const asset of json.assets || []) {
      if (asset.name.startsWith('assets/main.') && asset.name.endsWith('.js')) initial.add(asset.name);
    }
  }
  const measured = await measureOutput(outDir, initial);
  return { ...measured, buildMs: Math.round(performance.now() - started) };
}

function manifestInitialFiles(manifest) {
  const byKey = new Map(Object.entries(manifest));
  const initial = new Set();
  const queue = [];

  for (const [key, value] of byKey) {
    if (value.isEntry) queue.push(key);
  }

  const seen = new Set();
  while (queue.length) {
    const key = queue.shift();
    if (!key || seen.has(key) || !byKey.has(key)) continue;
    seen.add(key);
    const node = byKey.get(key);
    if (node.file?.endsWith('.js')) initial.add(node.file);
    for (const imported of node.imports || []) queue.push(imported);
  }
  return initial;
}

async function buildVite(scenario) {
  const outDir = outDirFor('vite', scenario.id);
  await rm(outDir, { recursive: true, force: true });
  const started = performance.now();
  await viteBuild({
    configFile: false,
    root,
    logLevel: 'silent',
    build: {
      outDir,
      emptyOutDir: true,
      manifest: true,
      minify: 'esbuild',
      rollupOptions: {
        input: { main: entryPath(scenario.entry) },
        output: {
          format: 'es',
          entryFileNames: 'assets/[name]-[hash].js',
          chunkFileNames: 'assets/[name]-[hash].js',
          manualChunks: manualChunks(scenario.vendor),
        },
      },
    },
  });

  const manifestPath = path.join(outDir, '.vite', 'manifest.json');
  const manifest = JSON.parse(await readFile(manifestPath, 'utf8'));
  const initial = manifestInitialFiles(manifest);
  const measured = await measureOutput(outDir, initial);
  return { ...measured, buildMs: Math.round(performance.now() - started) };
}

async function buildRollup(scenario) {
  const outDir = outDirFor('rollup', scenario.id);
  await rm(outDir, { recursive: true, force: true });
  const started = performance.now();
  const bundle = await rollup({
    input: { main: entryPath(scenario.entry) },
    plugins: [nodeResolve({ browser: true }), commonjs()],
    onwarn(warning, warn) {
      if (warning.code === 'CIRCULAR_DEPENDENCY') return;
      warn(warning);
    },
  });
  const { output } = await bundle.write({
    dir: outDir,
    format: 'es',
    entryFileNames: 'assets/[name]-[hash].js',
    chunkFileNames: 'assets/[name]-[hash].js',
    manualChunks: manualChunks(scenario.vendor),
    plugins: [terser()],
  });
  await bundle.close();

  const chunks = new Map(output.filter((item) => item.type === 'chunk').map((item) => [item.fileName, item]));
  const initial = new Set();
  const visit = (fileName) => {
    if (initial.has(fileName) || !chunks.has(fileName)) return;
    initial.add(fileName);
    for (const imported of chunks.get(fileName).imports || []) visit(imported);
  };
  for (const [fileName, chunk] of chunks) {
    if (chunk.isEntry) visit(fileName);
  }
  const measured = await measureOutput(outDir, initial);
  return { ...measured, buildMs: Math.round(performance.now() - started) };
}

const builders = { webpack: buildWebpack, vite: buildVite, rollup: buildRollup };

async function main() {
  await rm(distRoot, { recursive: true, force: true });
  await mkdir(resultsDir, { recursive: true });
  const rows = [];
  const details = {};

  for (const scenario of scenarios) {
    for (const bundler of bundlers) {
      process.stdout.write(`building ${bundler}/${scenario.id}\n`);
      const result = await builders[bundler](scenario);
      const key = `${bundler}/${scenario.id}`;
      details[key] = result.files;
      const { files, ...summary } = result;
      rows.push({ scenario: scenario.id, group: scenario.group, bundler, ...summary });
    }
  }

  const packageJson = JSON.parse(await readFile(path.join(root, 'package.json'), 'utf8'));
  const payload = {
    methodology: {
      generatedAt: new Date().toISOString(),
      node: process.version,
      npmDependencies: { ...packageJson.dependencies, ...packageJson.devDependencies },
      compression: 'gzip level 9 and Brotli quality 11, measured per emitted JavaScript file and summed',
      initialDefinition: 'entry chunk plus statically imported chunks; dynamic chunks count as lazy',
      caveat: 'production defaults are compared as shipped: webpack uses its minimizer, Vite uses esbuild, and bare Rollup uses terser in this lab',
    },
    rows,
  };

  await writeFile(path.join(resultsDir, 'bundle-matrix.json'), `${JSON.stringify(payload, null, 2)}\n`);
  await writeFile(path.join(resultsDir, 'bundle-matrix-files.json'), `${JSON.stringify(details, null, 2)}\n`);
  const header = 'scenario,group,bundler,jsFiles,initialFiles,totalBytes,gzipBytes,brotliBytes,initialBytes,gzipInitialBytes,brotliInitialBytes,lazyBytes,buildMs';
  const csv = [header, ...rows.map((row) => [
    row.scenario,
    row.group,
    row.bundler,
    row.jsFiles,
    row.initialFiles,
    row.totalBytes,
    row.gzipBytes,
    row.brotliBytes,
    row.initialBytes,
    row.gzipInitialBytes,
    row.brotliInitialBytes,
    row.lazyBytes,
    row.buildMs,
  ].join(','))].join('\n');
  await writeFile(path.join(resultsDir, 'bundle-matrix.csv'), `${csv}\n`);
  process.stdout.write(`wrote ${rows.length} rows to results/bundle-matrix.json\n`);
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
