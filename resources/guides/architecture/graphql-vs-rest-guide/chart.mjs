const copy = {
  en: {
    title: 'One screen, very different request fan-out',
    mobileTitle: 'Request fan-out for one screen',
    subtitle: '10 posts with distinct authors · measured {date} · local fixture',
    mobileSubtitle: '10 posts · distinct authors · measured {date}',
    browser: 'browser → API',
    downstream: 'API layer → REST',
    labels: {
      'rest-resource-orchestration': 'REST resource endpoints',
      'rest-bff-facade': 'REST BFF facade',
      'graphql-naive-proxy': 'GraphQL naive proxy',
      'graphql-batched-proxy': 'GraphQL + DataLoader',
      'graphql-batched-persisted-repeat': 'Persisted query repeat',
    },
    mobileLabels: {
      'rest-resource-orchestration': 'REST resources',
      'rest-bff-facade': 'REST BFF',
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
    downstream: 'capa API → REST',
    labels: {
      'rest-resource-orchestration': 'Endpoints REST de recursos',
      'rest-bff-facade': 'Fachada BFF REST',
      'graphql-naive-proxy': 'Proxy GraphQL ingenuo',
      'graphql-batched-proxy': 'GraphQL + DataLoader',
      'graphql-batched-persisted-repeat': 'Persisted query repetida',
    },
    mobileLabels: {
      'rest-resource-orchestration': 'REST recursos',
      'rest-bff-facade': 'BFF REST',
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
  const height = 450;
  const labelX = 24;
  const barX = 245;
  const barMaxWidth = width - barX - 86;
  const maxTotal = Math.max(...result.arms.map((arm) => arm.browserRequests + arm.downstreamRestRequests));
  const scale = barMaxWidth / maxTotal;
  const rowHeight = 54;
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
  const height = 560;
  const margin = 16;
  const barX = margin;
  const barMaxWidth = width - margin * 2 - 48;
  const maxTotal = Math.max(...result.arms.map((arm) => arm.browserRequests + arm.downstreamRestRequests));
  const scale = barMaxWidth / maxTotal;
  const rowHeight = 74;
  const firstRowY = 128;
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

const apqCopy = {
  en: {
    title: 'Where the persisted-query bytes go',
    mobileTitle: 'Persisted-query byte anatomy',
    subtitle: 'Measured request-target and body bytes · headers excluded',
    mobileSubtitle: 'Measured bytes · headers excluded',
    normal: 'Normal POST',
    persisted: 'Persisted-query GET',
    total: '{total} bytes',
    parts: {
      target: 'target /',
      body: 'JSON body',
      prefix: '/? prefix',
      operationName: 'operationName',
      variables: 'variables',
      extensions: 'APQ extensions',
      separators: '& separators',
    },
    components: 'Byte components',
    note: 'The extensions parameter carries the hash, but URL-encoding the JSON envelope makes it the largest slice.',
    mobileNote: 'The encoded APQ extensions object is the largest slice.',
  },
  es: {
    title: 'A dónde se van los bytes de la persisted query',
    mobileTitle: 'Anatomía de bytes de la persisted query',
    subtitle: 'Bytes medidos de target y body · sin headers',
    mobileSubtitle: 'Bytes medidos · sin headers',
    normal: 'POST normal',
    persisted: 'GET de persisted query',
    total: '{total} bytes',
    parts: {
      target: 'destino /',
      body: 'body JSON',
      prefix: 'prefijo /?',
      operationName: 'operationName',
      variables: 'variables',
      extensions: 'extensiones APQ',
      separators: 'separadores &',
    },
    components: 'Componentes de bytes',
    note: 'El parámetro extensions lleva el hash, pero la codificación URL del sobre JSON lo convierte en la porción mayor.',
    mobileNote: 'El objeto extensions de APQ codificado es la porción mayor.',
  },
};

const apqColors = {
  target: '#64748b',
  body: '#2563eb',
  prefix: '#64748b',
  operationName: '#0ea5e9',
  variables: '#14b8a6',
  extensions: '#f97316',
  separators: '#94a3b8',
};

function renderApqBar({ row, x, y, scale, height }) {
  let offset = 0;
  let body = '';
  for (const part of row.parts) {
    const width = Math.max(1.5, part.bytes * scale);
    body += `<rect x="${x + offset}" y="${y}" width="${width}" height="${height}" rx="2" fill="${apqColors[part.id] ?? colors.browser}"/>`;
    offset += width;
  }
  return { body, width: offset };
}

function apqLegend(l, parts, x, y, columnWidth, columns) {
  return parts.map((part, index) => {
    const column = index % columns;
    const row = Math.floor(index / columns);
    const lx = x + column * columnWidth;
    const ly = y + row * 24;
    return `<rect x="${lx}" y="${ly - 9}" width="12" height="9" rx="2" fill="${apqColors[part.id] ?? colors.browser}"/>`
      + text(lx + 18, ly, `${l.parts[part.id] ?? part.id} · ${part.bytes} B`, { size: 11 });
  }).join('');
}

export function renderApqByteChart(result, lang = 'en', mobile = false) {
  const l = apqCopy[lang] ?? apqCopy.en;
  return mobile ? renderMobileApqByteChart(result, l) : renderDesktopApqByteChart(result, l);
}

function renderDesktopApqByteChart(result, l) {
  const width = 920;
  const height = 330;
  const margin = 24;
  const barX = 190;
  const barMaxWidth = 620;
  const maxBytes = Math.max(
    result.apq.byteAnatomy.normalPost.totalBytes,
    result.apq.byteAnatomy.persistedGet.totalBytes,
  );
  const scale = barMaxWidth / maxBytes;

  let body = text(margin, 34, l.title, { size: 21, fill: colors.heading, weight: 700 });
  body += text(margin, 58, l.subtitle, { size: 11, fill: colors.muted });

  const rows = [
    ['normalPost', l.normal, 112],
    ['persistedGet', l.persisted, 182],
  ];
  for (const [id, label, y] of rows) {
    const row = result.apq.byteAnatomy[id];
    const rendered = renderApqBar({ row, x: barX, y, scale, height: 26 });
    body += text(margin, y + 18, label, { size: 12, fill: colors.heading, weight: 600 });
    body += rendered.body;
    body += text(barX + rendered.width + 10, y + 18, l.total.replace('{total}', row.totalBytes), {
      size: 12,
      fill: colors.heading,
      weight: 700,
    });
  }

  const allParts = [
    ...result.apq.byteAnatomy.normalPost.parts,
    ...result.apq.byteAnatomy.persistedGet.parts,
  ];
  body += text(margin, 238, l.components, { size: 12, fill: colors.heading, weight: 600 });
  body += apqLegend(l, allParts, margin, 262, 210, 4);
  body += text(margin, height - 16, l.note, { size: 11, fill: colors.muted });
  return svg(width, height, l.title, body);
}

function renderMobileApqByteChart(result, l) {
  const width = 360;
  const height = 400;
  const margin = 16;
  const barX = margin;
  const barMaxWidth = width - margin * 2;
  const maxBytes = Math.max(
    result.apq.byteAnatomy.normalPost.totalBytes,
    result.apq.byteAnatomy.persistedGet.totalBytes,
  );
  const scale = barMaxWidth / maxBytes;

  let body = text(margin, 28, l.mobileTitle, { size: 16, fill: colors.heading, weight: 700 });
  body += text(margin, 50, l.mobileSubtitle, { size: 11, fill: colors.muted });

  const rows = [
    ['normalPost', l.normal, 100],
    ['persistedGet', l.persisted, 178],
  ];
  for (const [id, label, y] of rows) {
    const row = result.apq.byteAnatomy[id];
    const rendered = renderApqBar({ row, x: barX, y, scale, height: 24 });
    body += text(margin, y - 10, label, { size: 12, fill: colors.heading, weight: 600 });
    body += rendered.body;
    body += text(margin, y + 42, l.total.replace('{total}', row.totalBytes), {
      size: 12,
      fill: colors.heading,
      weight: 700,
    });
  }

  const allParts = [
    ...result.apq.byteAnatomy.normalPost.parts,
    ...result.apq.byteAnatomy.persistedGet.parts,
  ];
  body += text(margin, 260, l.components, { size: 12, fill: colors.heading, weight: 600 });
  body += apqLegend(l, allParts, margin, 286, 164, 2);
  body += text(margin, height - 16, l.mobileNote, { size: 11, fill: colors.muted });
  return svg(width, height, l.mobileTitle, body);
}
