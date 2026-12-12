const copy = {
  en: {
    title: 'One screen, very different request fan-out',
    mobileTitle: 'Request fan-out for one screen',
    subtitle: '10 posts with distinct authors · measured {date} · local fixture',
    mobileSubtitle: '10 posts · distinct authors · measured {date}',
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
    mobileNote: 'Segments are network layers; length counts requests, not latency.',
  },
  es: {
    title: 'Una pantalla, un fan-out de requests muy distinto',
    mobileTitle: 'Fan-out de requests de una pantalla',
    subtitle: '10 posts con autores distintos · medido el {date} · fixture local',
    mobileSubtitle: '10 posts · autores distintos · medido el {date}',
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
    mobileNote: 'Segmentos por capa; la longitud cuenta requests, no latencia.',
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
  return mobile ? renderMobileFanoutChart(result, l) : renderDesktopFanoutChart(result, l);
}

function renderDesktopFanoutChart(result, l) {
  const width = 920;
  const height = 420;
  const labelX = 24;
  const barX = 245;
  const barMaxWidth = width - barX - 86;
  const maxTotal = Math.max(...result.arms.map((arm) => arm.browserRequests + arm.downstreamRestRequests));
  const scale = barMaxWidth / maxTotal;
  const rowHeight = 58;
  const firstRowY = 122;
  const date = result.methodology.generatedAt.slice(0, 10);

  let body = text(20, 34, l.title, {
    size: 21,
    fill: colors.heading,
    weight: 700,
  });
  body += text(20, 58, l.subtitle.replace('{date}', date), { size: 11, fill: colors.muted });

  body += `<rect x="20" y="76" width="15" height="10" rx="2" fill="${colors.browser}"/>`;
  body += text(41, 85, l.browser, { size: 11 });
  body += `<rect x="150" y="76" width="15" height="10" rx="2" fill="${colors.downstream}"/>`;
  body += text(171, 85, l.downstream, { size: 11 });

  for (let tick = 0; tick <= maxTotal; tick += 2) {
    const x = barX + tick * scale;
    body += `<line x1="${x}" y1="${firstRowY - 18}" x2="${x}" y2="${height - 58}" stroke="${colors.grid}" stroke-width="1"/>`;
    body += text(x, height - 42, tick, { size: 11, fill: colors.muted, anchor: 'middle' });
  }

  result.arms.forEach((arm, index) => {
    const y = firstRowY + index * rowHeight;
    const browserWidth = Math.max(2, arm.browserRequests * scale);
    const downstreamWidth = arm.downstreamRestRequests * scale;
    const total = arm.browserRequests + arm.downstreamRestRequests;

    body += text(labelX, y + 15, l.labels[arm.id] ?? arm.id, {
      size: 12,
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
      size: 11,
      fill: colors.heading,
      weight: 700,
    });
    body += text(barX, y + 39, l.countDetail.replace('{total}', total), {
      size: 11,
      fill: colors.muted,
    });
  });

  body += text(20, height - 16, l.note, { size: 11, fill: colors.muted });
  return svg(width, height, l.title, body);
}

function renderMobileFanoutChart(result, l) {
  const width = 360;
  const height = 500;
  const margin = 16;
  const barX = margin;
  const barMaxWidth = width - margin * 2 - 48;
  const maxTotal = Math.max(...result.arms.map((arm) => arm.browserRequests + arm.downstreamRestRequests));
  const scale = barMaxWidth / maxTotal;
  const rowHeight = 82;
  const firstRowY = 132;
  const date = result.methodology.generatedAt.slice(0, 10);

  let body = text(margin, 28, l.mobileTitle, {
    size: 16,
    fill: colors.heading,
    weight: 700,
  });
  body += text(margin, 50, l.mobileSubtitle.replace('{date}', date), { size: 11, fill: colors.muted });

  body += `<rect x="${margin}" y="66" width="15" height="10" rx="2" fill="${colors.browser}"/>`;
  body += text(margin + 21, 75, l.browser, { size: 11 });
  body += `<rect x="128" y="66" width="15" height="10" rx="2" fill="${colors.downstream}"/>`;
  body += text(149, 75, l.downstream, { size: 11 });

  for (let tick = 0; tick <= maxTotal; tick += 4) {
    const x = barX + tick * scale;
    body += `<line x1="${x}" y1="${firstRowY - 28}" x2="${x}" y2="${height - 58}" stroke="${colors.grid}" stroke-width="1"/>`;
    body += text(x, height - 42, tick, { size: 11, fill: colors.muted, anchor: 'middle' });
  }

  result.arms.forEach((arm, index) => {
    const y = firstRowY + index * rowHeight;
    const browserWidth = Math.max(2, arm.browserRequests * scale);
    const downstreamWidth = arm.downstreamRestRequests * scale;
    const total = arm.browserRequests + arm.downstreamRestRequests;

    body += text(margin, y - 8, l.mobileLabels[arm.id] ?? arm.id, {
      size: 12,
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
      size: 12,
      fill: colors.heading,
      weight: 700,
    });
    body += text(barX, y + 42, l.mobileCountDetail.replace('{total}', total), {
      size: 11,
      fill: colors.muted,
    });
  });

  body += text(margin, height - 14, l.mobileNote, { size: 11, fill: colors.muted });
  return svg(width, height, l.mobileTitle, body);
}
