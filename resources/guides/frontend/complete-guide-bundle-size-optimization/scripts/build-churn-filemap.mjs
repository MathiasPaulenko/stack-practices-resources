import { mkdir, readFile, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const resultsDir = path.join(root, 'results');

const copy = {
  en: {
    title: 'Which files survive a one-line change',
    mobileTitle: 'Files surviving a one-line change',
    sub: 'v2 emitted files · green = identical content-hash filename, red = must download again · {date}',
    reused: 'reused', invalidated: 'invalidated',
    single: 'single bundle', vendor: 'vendor chunk',
    note: 'Filenames are content-hashed; a different name means a returning browser downloads the file again.',
  },
  es: {
    title: 'Qué archivos sobreviven a un cambio de una línea',
    mobileTitle: 'Archivos tras un cambio de una línea',
    sub: 'archivos emitidos en v2 · verde = mismo nombre con content-hash, rojo = hay que descargarlo de nuevo · {date}',
    reused: 'reutilizado', invalidated: 'invalidado',
    single: 'bundle único', vendor: 'vendor chunk',
    note: 'Los nombres llevan content-hash; un nombre distinto implica una descarga nueva para el usuario recurrente.',
  },
};

function esc(v) {
  return String(v).replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;').replaceAll('"', '&quot;');
}
function text(x, y, v, o = {}) {
  return `<text x="${x}" y="${y}" font-family="Inter,Arial" font-size="${o.size || 11}" fill="${o.fill || '#334155'}"${o.anchor ? ` text-anchor="${o.anchor}"` : ''}${o.weight ? ` font-weight="${o.weight}"` : ''}>${esc(v)}</text>`;
}
function svg(w, h, aria, body) {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" role="img" aria-label="${esc(aria)}"><rect width="100%" height="100%" fill="#fff"/>${body}</svg>
`;
}
function fmtKiB(b, lang, d = 1) {
  const f = (b / 1024).toFixed(d);
  return lang === 'es' ? f.replace('.', ',') : f;
}
function shortName(file) {
  return path.basename(file).split('.')[0];
}

function chart(data, lang, mobile) {
  const l = copy[lang];
  const width = mobile ? 430 : 920;
  const height = mobile ? 500 : 430;
  const barX = mobile ? 20 : 200;
  const barW = width - barX - (mobile ? 30 : 210);
  const rowGap = mobile ? 66 : 48;
  let body = text(20, 30, mobile ? l.mobileTitle : l.title, { size: mobile ? 16 : 20, fill: '#0f172a', weight: 700 });
  body += text(20, 53, l.sub.replace('{date}', data.methodology.generatedAt.slice(0, 10)), { size: mobile ? 10 : 11 });
  body += `<rect x="20" y="68" width="16" height="9" rx="2" fill="#16a34a"/>${text(42, 76, l.reused, { size: 10 })}`;
  body += `<rect x="120" y="68" width="16" height="9" rx="2" fill="#dc2626"/>${text(142, 76, l.invalidated, { size: 10 })}`;
  const order = { 'single-bundle': l.single, 'vendor-chunk': l.vendor };
  data.comparisons.forEach((cmp, i) => {
    const v1Names = new Set(cmp.v1Files.map((f) => f.file));
    const y = 104 + i * rowGap;
    const label = `${cmp.bundler} · ${order[cmp.strategy]}`;
    if (mobile) {
      body += text(20, y, label, { size: 11, fill: '#0f172a', weight: 700 });
      body += text(20, y + 15, `${l.invalidated}: ${fmtKiB(cmp.invalidatedBytes, lang)} KiB`, { size: 9, fill: '#dc2626' });
    } else {
      body += text(20, y + 22, label, { size: 12, fill: '#0f172a', weight: 700 });
      body += text(barX + barW + 12, y + 14, l.invalidated, { size: 9, fill: '#64748b' });
      body += text(barX + barW + 12, y + 27, `${fmtKiB(cmp.invalidatedBytes, lang)} KiB`, { size: 11, fill: '#dc2626', weight: 700 });
    }
    const total = cmp.v2Files.reduce((s, f) => s + f.bytes, 0);
    let x = barX;
    const barY = mobile ? y + 22 : y + 4;
    cmp.v2Files.forEach((f) => {
      const w = Math.max(2, f.bytes / total * barW);
      const reused = v1Names.has(f.file);
      body += `<rect x="${x}" y="${barY}" width="${w}" height="24" rx="2" fill="${reused ? '#16a34a' : '#dc2626'}" opacity="${reused ? 0.8 : 0.9}" stroke="#fff"/>`;
      if (w > 64) body += text(x + 6, barY + 16, `${shortName(f.file)} · ${fmtKiB(f.bytes, lang)}`, { size: 9, fill: '#fff' });
      else if (w > 26) body += text(x + w / 2, barY + 16, shortName(f.file), { size: 8, anchor: 'middle', fill: '#fff' });
      x += w;
    });
  });
  body += text(20, height - 16, l.note, { size: mobile ? 9 : 10, fill: '#64748b' });
  return svg(width, height, mobile ? l.mobileTitle : l.title, body);
}

async function main() {
  const data = JSON.parse(await readFile(path.join(resultsDir, 'cache-churn.json'), 'utf8'));
  await mkdir(resultsDir, { recursive: true });
  for (const lang of ['en', 'es']) {
    await writeFile(path.join(resultsDir, `bundle-cache-churn-files${lang === 'es' ? '.es' : ''}.svg`), chart(data, lang, false));
    await writeFile(path.join(resultsDir, `bundle-cache-churn-files-mobile${lang === 'es' ? '.es' : ''}.svg`), chart(data, lang, true));
  }
  process.stdout.write('wrote cache churn file map SVG evidence\n');
}
main().catch((e) => { console.error(e); process.exitCode = 1; });
