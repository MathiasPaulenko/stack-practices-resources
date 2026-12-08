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
const generatedDir = path.join(root, '.generated');
const distRoot = path.join(root, 'dist', 'cache-churn');
const resultsDir = path.join(root, 'results');

function entrySource(version) {
  return `import { groupBy } from 'lodash-es';
import { orders } from '../src/lib/data.js';
import { mount } from '../src/lib/shell.js';

const release = '${version}';
const grouped = groupBy(orders, 'status');
mount(\`<p>release \${release}: \${Object.keys(grouped).join(',')}</p>\`);
`;
}

async function writeEntries() {
  await mkdir(generatedDir, { recursive: true });
  await writeFile(path.join(generatedDir, 'cache-v1.js'), entrySource('1.0.0'));
  await writeFile(path.join(generatedDir, 'cache-v2.js'), entrySource('1.0.1'));
}

function manualChunks(vendor) {
  if (!vendor) return undefined;
  return (id) => (id.includes('node_modules') ? 'vendor' : undefined);
}

async function buildWebpack(entry, outDir, vendor) {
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
    optimization: vendor
      ? {
          runtimeChunk: 'single',
          splitChunks: {
            chunks: 'all',
            cacheGroups: {
              vendor: { test: /[\\/]node_modules[\\/]/, name: 'vendor', chunks: 'all', enforce: true },
            },
          },
        }
      : undefined,
    stats: 'none',
  };
  await new Promise((resolve, reject) => {
    webpack(config, (error, stats) => {
      if (error) reject(error);
      else if (stats?.hasErrors()) reject(new Error(stats.toString({ errors: true })));
      else resolve();
    });
  });
}

async function buildVite(entry, outDir, vendor) {
  await viteBuild({
    configFile: false,
    root,
    logLevel: 'silent',
    build: {
      outDir,
      emptyOutDir: true,
      minify: 'esbuild',
      rollupOptions: {
        input: { main: entry },
        output: {
          format: 'es',
          entryFileNames: 'assets/[name]-[hash].js',
          chunkFileNames: 'assets/[name]-[hash].js',
          manualChunks: manualChunks(vendor),
        },
      },
    },
  });
}

async function buildRollup(entry, outDir, vendor) {
  const bundle = await rollup({
    input: { main: entry },
    plugins: [nodeResolve({ browser: true }), commonjs()],
  });
  await bundle.write({
    dir: outDir,
    format: 'es',
    entryFileNames: 'assets/[name]-[hash].js',
    chunkFileNames: 'assets/[name]-[hash].js',
    manualChunks: manualChunks(vendor),
    plugins: [terser()],
  });
  await bundle.close();
}

const builders = { webpack: buildWebpack, vite: buildVite, rollup: buildRollup };

async function listFiles(dir) {
  const files = [];
  async function walk(current) {
    for (const item of await readdir(current, { withFileTypes: true })) {
      const full = path.join(current, item.name);
      if (item.isDirectory()) await walk(full);
      else if (item.name.endsWith('.js')) files.push(full);
    }
  }
  await walk(dir);
  const rows = [];
  for (const file of files.sort()) {
    const buffer = await readFile(file);
    rows.push({
      file: path.relative(dir, file).replaceAll(path.sep, '/'),
      bytes: buffer.length,
      gzipBytes: gzipSync(buffer, { level: 9 }).length,
      brotliBytes: brotliCompressSync(buffer, {
        params: { [constants.BROTLI_PARAM_QUALITY]: 11 },
      }).length,
    });
  }
  return rows;
}

async function buildPair(bundler, strategy) {
  const vendor = strategy === 'vendor-chunk';
  const rows = {};
  for (const version of ['v1', 'v2']) {
    const entry = path.join(generatedDir, `cache-${version}.js`);
    const outDir = path.join(distRoot, bundler, strategy, version);
    await rm(outDir, { recursive: true, force: true });
    await builders[bundler](entry, outDir, vendor);
    rows[version] = await listFiles(outDir);
  }
  return rows;
}

async function main() {
  await writeEntries();
  await rm(distRoot, { recursive: true, force: true });
  await mkdir(resultsDir, { recursive: true });
  const comparisons = [];

  for (const bundler of ['webpack', 'vite', 'rollup']) {
    for (const strategy of ['single-bundle', 'vendor-chunk']) {
      process.stdout.write(`building cache churn ${bundler}/${strategy}\n`);
      const pair = await buildPair(bundler, strategy);
      const v1Names = new Set(pair.v1.map((file) => file.file));
      const unchanged = pair.v2.filter((file) => v1Names.has(file.file));
      const invalidated = pair.v2.filter((file) => !v1Names.has(file.file));
      const sum = (files, key) => files.reduce((total, file) => total + file[key], 0);
      comparisons.push({
        bundler,
        strategy,
        change: 'single user-visible version string changed from 1.0.0 to 1.0.1',
        v1Files: pair.v1,
        v2Files: pair.v2,
        totalBytesV2: sum(pair.v2, 'bytes'),
        unchangedBytes: sum(unchanged, 'bytes'),
        invalidatedBytes: sum(invalidated, 'bytes'),
        invalidatedGzipBytes: sum(invalidated, 'gzipBytes'),
        invalidatedBrotliBytes: sum(invalidated, 'brotliBytes'),
        invalidatedFileCount: invalidated.length,
      });
    }
  }

  const payload = {
    methodology: {
      generatedAt: new Date().toISOString(),
      node: process.version,
      cacheRule: 'a file counts as reusable only when its content-hash filename is identical across both builds; changed filenames count as bytes a returning browser must download again',
    },
    comparisons,
  };
  await writeFile(path.join(resultsDir, 'cache-churn.json'), `${JSON.stringify(payload, null, 2)}\n`);
  process.stdout.write('wrote results/cache-churn.json\n');
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
