import { mkdir, readFile, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const resultsDir = path.join(root, 'results');

const colors = {
  text: '#172033',
  muted: '#5d6b82',
  grid: '#e4e9f2',
  initial: '#175cd3',
  total: '#a6b4c8',
  webpack: '#175cd3',
  vite: '#7a5af8',
  rollup: '#b42318',
  warning: '#dc6803',
  good: '#067647',
};

const labels = {
  en: {
    measured: 'measured',
    initial: 'initial JS',
    total: 'total JS',
    kib: 'KiB',
    splitTitle: 'Splitting moves bytes; dependency swaps remove them',
    splitTitleMobile: 'Splitting moves bytes; swaps remove them',
    splitSub: 'Minified uncompressed bytes by scenario · log scale · measured {date} · lower is better',
    splitSubMobile: 'Minified bytes · log scale · measured {date}',
    chunkTitle: 'Forty chunks cost bytes before the network even starts',
    chunkTitleMobile: '40 chunks cost bytes before the network',
    chunkSub: 'Same report code split into 1, 8, or 40 dynamic chunks · total minified JavaScript',
    chunkSubMobile: 'Same report code in 1, 8, or 40 chunks · minified JS',
    cacheTitle: 'A vendor chunk did not shrink the build; it shrank the redeploy',
    cacheTitleMobile: 'Vendor chunks shrink the redeploy',
    cacheSub: 'Bytes a returning browser must download after changing one user-visible version string',
    cacheSubMobile: 'Bytes downloaded after a one-line version change',
    single: 'single bundle',
    vendor: 'vendor chunk',
    invalidated: 'invalidated on redeploy',
    scenarios: {
      'baseline-static': 'all upfront · moment + lodash',
      'dependency-swap': 'all upfront · date-fns + lodash-es',
      'route-split': 'route split · heavy deps',
      'route-split-swap': 'route split · swapped deps',
    },
    chunks: { 'split-1': '1 chunk', 'split-8': '8 chunks', 'split-40': '40 chunks' },
  },
  es: {
    measured: 'medido',
    initial: 'JS inicial',
    total: 'JS total',
    kib: 'KiB',
    splitTitle: 'El splitting mueve bytes; cambiar dependencias los elimina',
    splitTitleMobile: 'Splitting mueve bytes; cambiar deps los elimina',
    splitSub: 'Bytes minificados sin comprimir por escenario · escala logarítmica · medido {date} · menos es mejor',
    splitSubMobile: 'Bytes minificados · escala log · medido {date}',
    chunkTitle: 'Cuarenta chunks cuestan bytes antes incluso de tocar la red',
    chunkTitleMobile: '40 chunks cuestan bytes antes de la red',
    chunkSub: 'El mismo código de reporte dividido en 1, 8 o 40 chunks dinámicos · JavaScript minificado total',
    chunkSubMobile: 'El mismo reporte en 1, 8 o 40 chunks · JS minificado',
    cacheTitle: 'El vendor chunk no encogió el build; encogió el redespliegue',
    cacheTitleMobile: 'El vendor chunk encoge el redespliegue',
    cacheSub: 'Bytes que un navegador recurrente debe descargar tras cambiar una cadena visible de versión',
    cacheSubMobile: 'Bytes descargados tras cambiar una línea de versión',
    single: 'bundle único',
    vendor: 'vendor chunk',
    invalidated: 'invalidado al redesplegar',
    scenarios: {
      'baseline-static': 'todo upfront · moment + lodash',
      'dependency-swap': 'todo upfront · date-fns + lodash-es',
      'route-split': 'split por ruta · deps pesadas',
      'route-split-swap': 'split por ruta · deps cambiadas',
    },
    chunks: { 'split-1': '1 chunk', 'split-8': '8 chunks', 'split-40': '40 chunks' },
  },
};

function esc(value) {
  return String(value).replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;').replaceAll('"', '&quot;');
}

function text(x, y, value, options = {}) {
  const size = options.size || 11;
  const fill = options.fill || colors.muted;
  const anchor = options.anchor ? ` text-anchor="${options.anchor}"` : '';
  const weight = options.weight ? ` font-weight="${options.weight}"` : '';
  return `<text x="${x}" y="${y}" font-family="Inter,Arial" font-size="${size}" fill="${fill}"${anchor}${weight}>${esc(value)}</text>`;
}

function svg(width, height, aria, body) {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}" role="img" aria-label="${esc(aria)}"><rect width="100%" height="100%" fill="#ffffff"/>${body}</svg>\n`;
}

function fmtKiB(bytes, lang = 'en') {
  const formatted = (bytes / 1024).toFixed(bytes >= 10240 ? 0 : 1);
  return lang === 'es' ? formatted.replace('.', ',') : formatted;
}

function dateFrom(matrix) {
  return matrix.methodology.generatedAt.slice(0, 10);
}

function logX(value, min, max, left, width) {
  return left + ((Math.log10(value) - Math.log10(min)) / (Math.log10(max) - Math.log10(min))) * width;
}

function coreChart(matrix, lang, mobile) {
  const l = labels[lang];
  const scenarios = ['baseline-static', 'dependency-swap', 'route-split', 'route-split-swap'];
  const bundlers = ['webpack', 'vite', 'rollup'];
  const rows = matrix.rows.filter((row) => scenarios.includes(row.scenario));
  const width = mobile ? 430 : 1120;
  const panelHeight = mobile ? 178 : 142;
  const height = mobile ? 700 : 560;
  const left = mobile ? 142 : 190;
  const chartWidth = width - left - (mobile ? 96 : 76);
  const min = 500;
  const max = 380000;
  let body = text(20, 30, mobile ? l.splitTitleMobile : l.splitTitle, { size: mobile ? 15 : 19, fill: colors.text, weight: 700 });
  body += text(20, 52, (mobile ? l.splitSubMobile : l.splitSub).replace('{date}', dateFrom(matrix)), { size: mobile ? 10 : 11 });
  body += `<rect x="20" y="66" width="18" height="9" rx="2" fill="${colors.initial}"/>${text(44, 74, l.initial, { size: 10 })}`;
  body += `<rect x="${mobile ? 124 : 132}" y="66" width="18" height="9" rx="2" fill="${colors.total}"/>${text(mobile ? 148 : 156, 74, l.total, { size: 10 })}`;

  bundlers.forEach((bundler, panelIndex) => {
    const top = mobile ? 92 + panelIndex * 184 : 92 + panelIndex * 132;
    body += text(20, top + 12, bundler, { size: 13, fill: colors.text, weight: 700 });
    scenarios.forEach((scenario, rowIndex) => {
      const row = rows.find((item) => item.bundler === bundler && item.scenario === scenario);
      const y = top + 28 + rowIndex * (mobile ? 34 : 27);
      const label = mobile ? l.scenarios[scenario].replace(' · ', '\n') : l.scenarios[scenario];
      if (mobile) {
        const parts = label.split('\n');
        body += text(left - 10, y + 1, parts[0], { size: 10, anchor: 'end' });
        body += text(left - 10, y + 12, parts[1] || '', { size: 10, anchor: 'end' });
      } else {
        body += text(left - 12, y + 11, label, { size: 10.5, anchor: 'end' });
      }
      const totalX = logX(row.totalBytes, min, max, left, chartWidth);
      const initialX = logX(row.initialBytes, min, max, left, chartWidth);
      body += `<rect x="${left}" y="${y}" width="${Math.max(2, totalX - left)}" height="9" rx="2" fill="${colors.total}" opacity="0.72"/>`;
      body += `<rect x="${left}" y="${y + 11}" width="${Math.max(2, initialX - left)}" height="9" rx="2" fill="${colors.initial}"/>`;
      body += text(totalX + 6, y + 8, `${fmtKiB(row.totalBytes, lang)} ${l.total}`, { size: mobile ? 9 : 10, fill: colors.muted });
      body += text(initialX + 6, y + 19, `${fmtKiB(row.initialBytes, lang)} ${l.initial}`, { size: mobile ? 9 : 10, fill: colors.initial, weight: 700 });
    });
  });

  const axisY = height - 34;
  for (const tick of [1024, 10240, 102400, 380000]) {
    const x = logX(tick, min, max, left, chartWidth);
    body += `<line x1="${x}" y1="86" x2="${x}" y2="${axisY + 4}" stroke="${colors.grid}"/>`;
    body += text(x, axisY + 20, `${fmtKiB(tick, lang)} ${l.kib}`, { size: 10, anchor: 'middle' });
  }
  return svg(width, height, l.splitTitle, body);
}

function chunkChart(matrix, lang, mobile) {
  const l = labels[lang];
  const scenarios = ['split-1', 'split-8', 'split-40'];
  const bundlers = ['webpack', 'vite', 'rollup'];
  const rows = matrix.rows.filter((row) => scenarios.includes(row.scenario));
  const width = mobile ? 430 : 920;
  const height = mobile ? 500 : 430;
  const left = mobile ? 58 : 70;
  const top = 92;
  const chartWidth = width - left - (mobile ? 28 : 70);
  const chartHeight = height - top - 82;
  const max = Math.max(...rows.map((row) => row.totalBytes)) * 1.12;
  const xFor = (index) => left + (index / 2) * chartWidth;
  const yFor = (bytes) => top + chartHeight - (bytes / max) * chartHeight;
  let body = text(20, 30, mobile ? l.chunkTitleMobile : l.chunkTitle, { size: mobile ? 15 : 19, fill: colors.text, weight: 700 });
  body += text(20, 52, `${mobile ? l.chunkSubMobile : l.chunkSub} · ${l.measured} ${dateFrom(matrix)}`, { size: mobile ? 10 : 11 });

  bundlers.forEach((bundler, index) => {
    const x = 20 + index * (mobile ? 104 : 118);
    body += `<circle cx="${x + 5}" cy="70" r="4" fill="${colors[bundler]}"/>${text(x + 14, 74, bundler, { size: 10 })}`;
  });

  for (let step = 0; step <= 4; step += 1) {
    const value = (max / 4) * step;
    const y = yFor(value);
    body += `<line x1="${left}" y1="${y}" x2="${left + chartWidth}" y2="${y}" stroke="${colors.grid}"/>`;
    body += text(left - 8, y + 4, fmtKiB(value, lang), { size: 10, anchor: 'end' });
  }

  bundlers.forEach((bundler) => {
    const points = scenarios.map((scenario, index) => {
      const row = rows.find((item) => item.bundler === bundler && item.scenario === scenario);
      return { x: xFor(index), y: yFor(row.totalBytes), row };
    });
    body += `<polyline points="${points.map((point) => `${point.x},${point.y}`).join(' ')}" fill="none" stroke="${colors[bundler]}" stroke-width="3" stroke-linejoin="round"/>`;
    for (const point of points) {
      body += `<circle cx="${point.x}" cy="${point.y}" r="4.5" fill="${colors[bundler]}"/>`;
      body += text(point.x, point.y - 9, fmtKiB(point.row.totalBytes, lang), { size: mobile ? 9 : 10, anchor: 'middle', fill: colors[bundler], weight: 700 });
    }
  });

  scenarios.forEach((scenario, index) => {
    body += text(xFor(index), top + chartHeight + 26, l.chunks[scenario], { size: mobile ? 10 : 11, anchor: 'middle', fill: colors.text, weight: 600 });
  });
  body += text(20, height - 18, `${l.kib}; ${lang === 'es' ? 'las etiquetas son KiB minificados sin comprimir' : 'labels are uncompressed minified KiB'}`, { size: 10 });
  return svg(width, height, l.chunkTitle, body);
}

function cacheChart(cache, lang, mobile) {
  const l = labels[lang];
  const width = mobile ? 430 : 920;
  const height = mobile ? 510 : 420;
  const left = mobile ? 106 : 132;
  const top = 100;
  const chartWidth = width - left - (mobile ? 42 : 96);
  const max = Math.max(...cache.comparisons.map((row) => row.totalBytesV2)) * 1.08;
  const xFor = (bytes) => left + (bytes / max) * chartWidth;
  const rows = [];
  for (const bundler of ['webpack', 'vite', 'rollup']) {
    rows.push(cache.comparisons.find((row) => row.bundler === bundler && row.strategy === 'single-bundle'));
    rows.push(cache.comparisons.find((row) => row.bundler === bundler && row.strategy === 'vendor-chunk'));
  }
  let body = text(20, 30, mobile ? l.cacheTitleMobile : l.cacheTitle, { size: mobile ? 15 : 19, fill: colors.text, weight: 700 });
  body += text(20, 52, `${mobile ? l.cacheSubMobile : l.cacheSub} · ${l.measured} ${cache.methodology.generatedAt.slice(0, 10)}`, { size: mobile ? 10 : 11 });
  body += `<rect x="20" y="66" width="18" height="9" rx="2" fill="${colors.total}"/>${text(44, 74, l.total, { size: 10 })}`;
  body += `<rect x="${mobile ? 116 : 112}" y="66" width="18" height="9" rx="2" fill="${colors.warning}"/>${text(mobile ? 140 : 136, 74, l.invalidated, { size: 10 })}`;

  rows.forEach((row, index) => {
    const y = top + index * (mobile ? 58 : 43);
    const label = `${row.bundler} · ${row.strategy === 'single-bundle' ? l.single : l.vendor}`;
    if (mobile) {
      const [bundler, strategy] = label.split(' · ');
      body += text(left - 10, y + 10, bundler, { size: 10, anchor: 'end' });
      body += text(left - 10, y + 22, strategy, { size: 10, anchor: 'end' });
    } else {
      body += text(left - 12, y + 17, label, { size: 10.5, anchor: 'end' });
    }
    body += `<rect x="${left}" y="${y}" width="${Math.max(2, xFor(row.totalBytesV2) - left)}" height="12" rx="2" fill="${colors.total}" opacity="0.55"/>`;
    body += `<rect x="${left}" y="${y + 15}" width="${Math.max(2, xFor(row.invalidatedBytes) - left)}" height="12" rx="2" fill="${colors.warning}"/>`;
    body += text(xFor(row.totalBytesV2) + 6, y + 10, `${fmtKiB(row.totalBytesV2, lang)} total`, { size: mobile ? 9 : 10 });
    body += text(xFor(row.invalidatedBytes) + 6, y + 25, `${fmtKiB(row.invalidatedBytes, lang)} ${lang === 'es' ? 'invalidado' : 'invalid'}`, { size: mobile ? 9 : 10, fill: colors.warning, weight: 700 });
  });

  const axisY = top + rows.length * (mobile ? 58 : 43) + 8;
  for (const tick of [0, 5120, 10240, 15360]) {
    const x = xFor(tick);
    body += `<line x1="${x}" y1="92" x2="${x}" y2="${axisY}" stroke="${colors.grid}"/>`;
    body += text(x, axisY + 18, `${fmtKiB(tick, lang)}`, { size: 10, anchor: 'middle' });
  }
  body += text(20, height - 18, l.kib, { size: 10 });
  return svg(width, height, l.cacheTitle, body);
}

async function main() {
  const matrix = JSON.parse(await readFile(path.join(resultsDir, 'bundle-matrix.json'), 'utf8'));
  const cache = JSON.parse(await readFile(path.join(resultsDir, 'cache-churn.json'), 'utf8'));
  await mkdir(resultsDir, { recursive: true });
  for (const lang of ['en', 'es']) {
    const suffix = lang === 'es' ? '.es.svg' : '.svg';
    const files = [
      ['bundle-optimization-matrix', coreChart(matrix, lang, false)],
      ['bundle-optimization-matrix-mobile', coreChart(matrix, lang, true)],
      ['bundle-chunk-granularity', chunkChart(matrix, lang, false)],
      ['bundle-chunk-granularity-mobile', chunkChart(matrix, lang, true)],
      ['bundle-cache-churn', cacheChart(cache, lang, false)],
      ['bundle-cache-churn-mobile', cacheChart(cache, lang, true)],
    ];
    for (const [name, content] of files) {
      await writeFile(path.join(resultsDir, `${name}${suffix}`), content);
    }
  }
  process.stdout.write('wrote bundle SVG evidence charts to results/\n');
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
