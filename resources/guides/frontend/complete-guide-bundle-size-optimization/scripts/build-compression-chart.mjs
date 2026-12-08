import { mkdir, readFile, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const resultsDir = path.join(root, 'results');

const copy = {
  en: {
    title: 'One build, three different sizes',
    mobileTitle: 'One build, three sizes',
    sub: 'baseline-static · same emitted files measured minified, gzip and Brotli · {date}',
    min: 'minified', gzip: 'gzip', brotli: 'Brotli',
    note: 'Transfer cost shrinks; the browser still parses the uncompressed number.',
  },
  es: {
    title: 'Un build, tres tamaños distintos',
    mobileTitle: 'Un build, tres tamaños',
    sub: 'baseline-static · mismos archivos medidos minificado, gzip y Brotli · {date}',
    min: 'minificado', gzip: 'gzip', brotli: 'Brotli',
    note: 'El coste de red baja; el navegador sigue parseando el número sin comprimir.',
  },
};

const colors = { minified: '#64748b', gzip: '#2563eb', brotli: '#059669' };

function esc(v) {
  return String(v).replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;').replaceAll('"', '&quot;');
}
function text(x, y, v, o = {}) {
  return `<text x="${x}" y="${y}" font-family="Inter,Arial" font-size="${o.size || 11}" fill="${o.fill || '#334155'}"${o.anchor ? ` text-anchor="${o.anchor}"` : ''}${o.weight ? ` font-weight="${o.weight}"` : ''}>${esc(v)}</text>`;
}
function svg(w, h, aria, body) {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" role="img" aria-label="${esc(aria)}"><rect width="100%" height="100%" fill="#fff"/>${body}</svg>\n`;
}
function fmtKiB(b, lang) {
  const f = (b / 1024).toFixed(1);
  return lang === 'es' ? f.replace('.', ',') : f;
}

function chart(matrix, lang, mobile) {
  const l = copy[lang];
  const width = mobile ? 430 : 920;
  const height = mobile ? 430 : 390;
  const rows = matrix.rows.filter((r) => r.scenario === 'baseline-static');
  const max = Math.max(...rows.map((r) => r.totalBytes));
  const chartX = mobile ? 92 : 130;
  const chartW = width - chartX - 96;
  const rowH = 22;
  let body = text(20, 30, mobile ? l.mobileTitle : l.title, { size: mobile ? 16 : 20, fill: '#0f172a', weight: 700 });
  body += text(20, 53, l.sub.replace('{date}', matrix.methodology.generatedAt.slice(0, 10)), { size: mobile ? 10 : 11 });
  const legend = [[l.min, colors.minified], [l.gzip, colors.gzip], [l.brotli, colors.brotli]];
  legend.forEach(([name, color], i) => {
    const lx = 20 + i * (mobile ? 100 : 110);
    body += `<rect x="${lx}" y="68" width="16" height="9" rx="2" fill="${color}"/>${text(lx + 22, 76, name, { size: 10 })}`;
  });
  rows.forEach((row, gi) => {
    const gy = 112 + gi * (mobile ? 104 : 90);
    body += text(20, gy, row.bundler, { size: mobile ? 12 : 13, fill: '#0f172a', weight: 700 });
    const values = [['minified', row.totalBytes], ['gzip', row.gzipBytes], ['brotli', row.brotliBytes]];
    values.forEach(([key, bytes], bi) => {
      const y = gy + 8 + bi * rowH;
      const w = Math.max(2, bytes / max * chartW);
      body += `<rect x="${chartX}" y="${y}" width="${w}" height="14" rx="2" fill="${colors[key]}" opacity="${key === 'minified' ? 0.75 : 0.9}"/>`;
      body += text(chartX + w + 6, y + 11, `${fmtKiB(bytes, lang)} KiB`, { size: 10, fill: '#334155' });
    });
    if (mobile) {
      body += text(20, gy + 86, '', { size: 1 });
    }
  });
  body += text(20, height - 16, l.note, { size: mobile ? 9 : 10, fill: '#64748b' });
  return svg(width, height, mobile ? l.mobileTitle : l.title, body);
}

async function main() {
  const matrix = JSON.parse(await readFile(path.join(resultsDir, 'bundle-matrix.json'), 'utf8'));
  await mkdir(resultsDir, { recursive: true });
  for (const lang of ['en', 'es']) {
    await writeFile(path.join(resultsDir, `bundle-compression-layers${lang === 'es' ? '.es' : ''}.svg`), chart(matrix, lang, false));
    await writeFile(path.join(resultsDir, `bundle-compression-layers-mobile${lang === 'es' ? '.es' : ''}.svg`), chart(matrix, lang, true));
  }
  process.stdout.write('wrote compression layers SVG evidence\n');
}
main().catch((e) => { console.error(e); process.exitCode = 1; });
