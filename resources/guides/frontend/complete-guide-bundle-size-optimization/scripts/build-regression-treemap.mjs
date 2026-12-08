import { mkdir, readFile, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const resultsDir = path.join(root, 'results');

const copy = {
  en: {
    title: 'One import pulls a dependency subtree',
    mobileTitle: 'One import pulls a subtree',
    sub: 'webpack stats source bytes added by formatDistance · measured {date}',
    emitted: 'minified emitted delta',
    caveat: 'Treemap areas are source bytes before final minification; use them to find the offender, then verify emitted bytes',
    caveatMobile: 'Source-byte areas; verify the final delta in emitted bytes.',
    other: 'smaller helpers',
    helpersLabel: 'date-fns helpers',
    modules: 'modules',
    emittedWord: 'emitted',
  },
  es: {
    title: 'Un import arrastra un subárbol de dependencias',
    mobileTitle: 'Un import arrastra un subárbol',
    sub: 'bytes fuente añadidos en webpack stats por formatDistance · medido {date}',
    emitted: 'delta minificado emitido',
    caveat: 'Las áreas son bytes fuente antes de minificar; sirven para encontrar al responsable y luego verificar bytes emitidos',
    caveatMobile: 'Áreas en bytes fuente; verifica el delta final emitido.',
    other: 'helpers menores',
    helpersLabel: 'helpers de date-fns',
    modules: 'módulos',
    emittedWord: 'emitidos',
  },
};

function esc(value) {
  return String(value).replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;').replaceAll('"', '&quot;');
}

function text(x, y, value, options = {}) {
  const anchor = options.anchor ? ` text-anchor="${options.anchor}"` : '';
  const weight = options.weight ? ` font-weight="${options.weight}"` : '';
  return `<text x="${x}" y="${y}" font-family="Inter,Arial" font-size="${options.size || 11}" fill="${options.fill || '#334155'}"${anchor}${weight}>${esc(value)}</text>`;
}

function svg(width, height, aria, body) {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}" role="img" aria-label="${esc(aria)}"><rect width="100%" height="100%" fill="#ffffff"/>${body}</svg>\n`;
}

function fmtKiB(bytes, lang, digits = 1) {
  const formatted = (bytes / 1024).toFixed(digits);
  return lang === 'es' ? formatted.replace('.', ',') : formatted;
}

function fmtInt(value, lang) {
  return new Intl.NumberFormat(lang === 'es' ? 'es-ES' : 'en-US').format(value);
}

function shortName(name) {
  const bare = name
    .replace('node_modules/date-fns/', '')
    .replace('node_modules/', '')
    .replace('src/entries/', '')
    .replace('.mjs', '')
    .replace('.js', '');
  const aliases = {
    differenceInMonths: 'diffInMonths',
    differenceInSeconds: 'diffInSeconds',
    differenceInCalendarMonths: 'diffInCalMonths',
    differenceInMilliseconds: 'diffInMs',
    isLastDayOfMonth: 'isLastDay',
    getRoundingMethod: 'roundingMethod',
    'regression-after': 'app entry',
  };
  return aliases[bare] || bare;
}

function layout(nodes, x, y, width, height) {
  if (!nodes.length) return [];
  if (nodes.length === 1) return [{ ...nodes[0], x, y, width, height }];
  const total = nodes.reduce((sum, node) => sum + node.deltaBytes, 0);
  let acc = 0;
  let split = 1;
  for (; split < nodes.length; split += 1) {
    if (acc + nodes[split - 1].deltaBytes >= total / 2) break;
    acc += nodes[split - 1].deltaBytes;
  }
  split = Math.max(1, Math.min(nodes.length - 1, split));
  const leftNodes = nodes.slice(0, split);
  const rightNodes = nodes.slice(split);
  const leftTotal = leftNodes.reduce((sum, node) => sum + node.deltaBytes, 0);
  const ratio = leftTotal / total;
  if (width >= height) {
    const w1 = width * ratio;
    return [...layout(leftNodes, x, y, w1, height), ...layout(rightNodes, x + w1, y, width - w1, height)];
  }
  const h1 = height * ratio;
  return [...layout(leftNodes, x, y, width, h1), ...layout(rightNodes, x, y + h1, width, height - h1)];
}

function treemap(diff, lang, mobile) {
  const l = copy[lang];
  const width = mobile ? 430 : 920;
  const height = mobile ? 620 : 500;
  const rows = diff.topDeltas
    .filter((row) => row.deltaBytes > 0)
    .sort((a, b) => b.deltaBytes - a.deltaBytes);
  const total = rows.reduce((sum, row) => sum + row.deltaBytes, 0);
  const chartX = 20;
  const chartY = mobile ? 112 : 104;
  const chartW = width - 40;
  const chartH = height - chartY - (mobile ? 82 : 72);
  const rects = layout(rows, chartX, chartY, chartW, chartH);
  let body = text(20, 31, mobile ? l.mobileTitle : l.title, { size: mobile ? 16 : 20, fill: '#0f172a', weight: 700 });
  body += text(20, 54, l.sub.replace('{date}', diff.methodology.generatedAt.slice(0, 10)), { size: mobile ? 10 : 11 });
  body += `<rect x="20" y="70" width="16" height="10" rx="2" fill="#f97316"/>${text(42, 79, 'formatDistance', { size: 10, weight: 700 })}`;
  body += `<rect x="${mobile ? 150 : 150}" y="70" width="16" height="10" rx="2" fill="#3b82f6"/>${text(mobile ? 172 : 172, 79, l.helpersLabel, { size: 10 })}`;
  if (mobile) {
    body += text(20, 99, `${fmtKiB(total, lang)} KiB · ${l.emitted}: +${fmtKiB(diff.emittedBytes.delta, lang)} KiB`, { size: 10, fill: '#0f172a', weight: 700 });
  } else {
    body += text(width - 20, 79, `${fmtKiB(total, lang)} KiB · ${l.emitted}: +${fmtKiB(diff.emittedBytes.delta, lang)} KiB`, { size: 11, anchor: 'end', fill: '#0f172a', weight: 700 });
  }

  for (const rect of rects) {
    const isMain = rect.module.includes('formatDistance');
    const isApp = rect.module.startsWith('src/');
    const fill = isMain ? '#f97316' : isApp ? '#94a3b8' : '#3b82f6';
    body += `<rect x="${rect.x + 1}" y="${rect.y + 1}" width="${Math.max(0, rect.width - 2)}" height="${Math.max(0, rect.height - 2)}" rx="3" fill="${fill}" opacity="${isMain ? 0.95 : isApp ? 0.72 : 0.82}"/>`;
    const area = rect.width * rect.height;
    if ((mobile && area > 5200) || (!mobile && area > 3600)) {
      const label = shortName(rect.module);
      const sizeLabel = `${fmtKiB(rect.deltaBytes, lang)} KiB`;
      const cx = rect.x + rect.width / 2;
      const cy = rect.y + rect.height / 2;
      body += text(cx, cy - 4, label, { size: mobile ? 9 : 10.5, anchor: 'middle', fill: '#ffffff', weight: 700 });
      body += text(cx, cy + 12, sizeLabel, { size: mobile ? 9 : 10, anchor: 'middle', fill: '#ffffff' });
    }
  }
  body += text(20, height - 38, mobile ? l.caveatMobile : l.caveat, { size: mobile ? 9 : 10, fill: '#64748b' });
  body += text(20, height - 17, `${l.other}: ${rows.length - 1} ${l.modules} · ${l.emittedWord} ${fmtInt(diff.emittedBytes.before, lang)} → ${fmtInt(diff.emittedBytes.after, lang)} bytes`, { size: mobile ? 9 : 10, fill: '#64748b' });
  return svg(width, height, mobile ? l.mobileTitle : l.title, body);
}

async function main() {
  const diff = JSON.parse(await readFile(path.join(resultsDir, 'regression-diff.json'), 'utf8'));
  await mkdir(resultsDir, { recursive: true });
  for (const lang of ['en', 'es']) {
    await writeFile(path.join(resultsDir, `bundle-regression-treemap${lang === 'es' ? '.es' : ''}.svg`), treemap(diff, lang, false));
    await writeFile(path.join(resultsDir, `bundle-regression-treemap-mobile${lang === 'es' ? '.es' : ''}.svg`), treemap(diff, lang, true));
  }
  process.stdout.write('wrote regression treemap SVG evidence\n');
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
