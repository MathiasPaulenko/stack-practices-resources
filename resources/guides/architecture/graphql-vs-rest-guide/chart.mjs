const copy = {
  en: {
    title: 'One screen, very different request fan-out',
    mobileTitle: 'Request fan-out for one screen',
    subtitle: '10 posts with distinct authors · measured {date} · local fixture',
    browser: 'browser → API',
    downstream: 'GraphQL → REST',
    labels: {
      'rest-resource-orchestration': 'REST resource endpoints',
      'graphql-naive-proxy': 'GraphQL naive proxy',
      'graphql-batched-proxy': 'GraphQL + DataLoader',
      'graphql-batched-persisted-repeat': 'Persisted query repeat',
    },
    mobileLabels: {
      'rest-resource-orchestration': 'REST resources',
      'graphql-naive-proxy': 'GraphQL naive',
      'graphql-batched-proxy': 'GraphQL + DataLoader',
      'graphql-batched-persisted-repeat': 'Persisted repeat',
    },
    countDetail: '{total} counted HTTP requests',
    mobileCountDetail: '{total} total',
    note: 'Segments are different network layers; stack length is request count, not latency.',
  },
  es: {
    title: 'Una pantalla, un fan-out de requests muy distinto',
    mobileTitle: 'Fan-out de requests de una pantalla',
    subtitle: '10 posts con autores distintos · medido el {date} · fixture local',
    browser: 'navegador → API',
    downstream: 'GraphQL → REST',
    labels: {
      'rest-resource-orchestration': 'Endpoints REST de recursos',
      'graphql-naive-proxy': 'Proxy GraphQL ingenuo',
      'graphql-batched-proxy': 'GraphQL + DataLoader',
      'graphql-batched-persisted-repeat': 'Persisted query repetida',
    },
    mobileLabels: {
      'rest-resource-orchestration': 'REST recursos',
      'graphql-naive-proxy': 'GraphQL ingenuo',
      'graphql-batched-proxy': 'GraphQL + DataLoader',
      'graphql-batched-persisted-repeat': 'Persistida repetida',
    },
    countDetail: '{total} solicitudes HTTP contadas',
    mobileCountDetail: '{total} en total',
    note: 'Los segmentos son capas de red distintas; la longitud cuenta requests, no latencia.',
  },
};

const colors = {
  browser: '#2563eb',
  downstream: '#f97316',
  text: '#334155',
  heading: '#0f172a',
  muted: '#64748b',
  grid: '#e2e8f0',
};

function esc(value) {
  return String(value)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;');
}

function text(x, y, value, options = {}) {
  return `<text x="${x}" y="${y}" font-family="Inter,Arial,sans-serif" font-size="${options.size ?? 11}" fill="${options.fill ?? colors.text}"${options.anchor ? ` text-anchor="${options.anchor}"` : ''}${options.weight ? ` font-weight="${options.weight}"` : ''}>${esc(value)}</text>`;
}

function svg(width, height, aria, body) {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}" role="img" aria-label="${esc(aria)}"><rect width="100%" height="100%" fill="#fff"/>${body}</svg>\n`;
}

export function renderFanoutChart(result, lang = 'en', mobile = false) {
  const l = copy[lang] ?? copy.en;
  const width = mobile ? 430 : 920;
  const height = mobile ? 500 : 420;
  const labelX = mobile ? 18 : 24;
  const barX = mobile ? 150 : 245;
  const barMaxWidth = width - barX - (mobile ? 62 : 86);
  const maxTotal = Math.max(...result.arms.map((arm) => arm.browserRequests + arm.downstreamRestRequests));
  const scale = barMaxWidth / maxTotal;
  const rowHeight = mobile ? 76 : 58;
  const firstRowY = mobile ? 132 : 122;
  const labels = mobile ? l.mobileLabels : l.labels;
  const date = result.methodology.generatedAt.slice(0, 10);

  let body = text(20, mobile ? 30 : 34, mobile ? l.mobileTitle : l.title, {
    size: mobile ? 17 : 21,
    fill: colors.heading,
    weight: 700,
  });
  body += text(20, mobile ? 54 : 58, l.subtitle.replace('{date}', date), { size: mobile ? 10 : 11, fill: colors.muted });

  body += `<rect x="20" y="${mobile ? 72 : 76}" width="15" height="10" rx="2" fill="${colors.browser}"/>`;
  body += text(41, mobile ? 81 : 85, l.browser, { size: 10 });
  const legendX = mobile ? 132 : 150;
  body += `<rect x="${legendX}" y="${mobile ? 72 : 76}" width="15" height="10" rx="2" fill="${colors.downstream}"/>`;
  body += text(legendX + 21, mobile ? 81 : 85, l.downstream, { size: 10 });

  for (let tick = 0; tick <= maxTotal; tick += mobile ? 4 : 2) {
    const x = barX + tick * scale;
    body += `<line x1="${x}" y1="${firstRowY - 18}" x2="${x}" y2="${height - 58}" stroke="${colors.grid}" stroke-width="1"/>`;
    body += text(x, height - 42, tick, { size: 9, fill: colors.muted, anchor: 'middle' });
  }

  result.arms.forEach((arm, index) => {
    const y = firstRowY + index * rowHeight;
    const browserWidth = Math.max(2, arm.browserRequests * scale);
    const downstreamWidth = arm.downstreamRestRequests * scale;
    const total = arm.browserRequests + arm.downstreamRestRequests;

    body += text(labelX, y + 15, labels[arm.id] ?? arm.id, {
      size: mobile ? 11 : 12,
      fill: colors.heading,
      weight: 600,
    });
    body += `<rect x="${barX}" y="${y}" width="${browserWidth}" height="22" rx="3" fill="${colors.browser}"/>`;
    if (arm.downstreamRestRequests > 0) {
      body += `<rect x="${barX + browserWidth}" y="${y}" width="${downstreamWidth}" height="22" rx="3" fill="${colors.downstream}"/>`;
    }
    const parts = arm.downstreamRestRequests > 0
      ? `${arm.browserRequests}+${arm.downstreamRestRequests}`
      : `${arm.browserRequests}`;
    body += text(barX + browserWidth + downstreamWidth + 8, y + 16, parts, {
      size: mobile ? 10 : 11,
      fill: colors.heading,
      weight: 700,
    });
    const countDetail = (mobile ? l.mobileCountDetail : l.countDetail).replace('{total}', total);
    body += text(barX, y + 39, countDetail, {
      size: 9,
      fill: colors.muted,
    });
  });

  body += text(20, height - 16, l.note, { size: mobile ? 9 : 10, fill: colors.muted });
  return svg(width, height, mobile ? l.mobileTitle : l.title, body);
}
