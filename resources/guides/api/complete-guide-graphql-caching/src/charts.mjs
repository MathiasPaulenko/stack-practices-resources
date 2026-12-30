const COLORS = {
  ink: '#172033',
  muted: '#5d6b82',
  grid: '#d8e0ea',
  card: '#f7f9fc',
  blue: '#2563eb',
  teal: '#0f766e',
  orange: '#d97706',
  red: '#dc2626',
  green: '#15803d',
  violet: '#7c3aed',
};

function esc(value) {
  return String(value)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;');
}

function text(x, y, value, { size = 12, fill = COLORS.ink, weight = 400, anchor = 'start' } = {}) {
  return `<text x="${x}" y="${y}" font-family="Inter, Arial, sans-serif" font-size="${size}" font-weight="${weight}" fill="${fill}" text-anchor="${anchor}">${esc(value)}</text>`;
}

function wrapText(value, maxChars) {
  const words = value.split(' ');
  const lines = [];
  let current = '';
  for (const word of words) {
    const candidate = current ? `${current} ${word}` : word;
    if (candidate.length > maxChars && current) {
      lines.push(current);
      current = word;
    } else {
      current = candidate;
    }
  }
  if (current) lines.push(current);
  return lines;
}

function svg(width, height, label, body) {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}" role="img" aria-label="${esc(label)}"><rect width="100%" height="100%" rx="14" fill="#fff"/>${body}</svg>\n`;
}

function dateOf(payload) {
  return payload.measuredAt.slice(0, 10);
}

function decimal(value, lang, digits = 2) {
  const rendered = value.toFixed(digits);
  return lang === 'es' ? rendered.replace('.', ',') : rendered;
}

function fmtMs(value, lang) {
  return `${decimal(value / 1000, lang, 1)}s`;
}

const matrixCopy = {
  en: {
    title: 'Database work avoided by cache layer',
    subtitle: '12 catalog reads, four variable combinations · measured {date}',
    mobileSubtitle: '12 catalog reads, four variants · measured {date}',
    queries: 'DB queries',
    free: 'origin-free responses',
    labels: {
      'no-cache': 'No cache',
      dataloader: 'DataLoader per request',
      redis: 'DataLoader + Redis',
      'edge-apq': 'Redis + APQ GET + HTTP cache',
    },
    note: 'The edge arm also changes where hits happen: repeat reads stop before the GraphQL process.',
  },
  es: {
    title: 'Trabajo de base de datos evitado por capa',
    subtitle: '12 lecturas de catálogo, cuatro combinaciones de variables · medido el {date}',
    mobileSubtitle: '12 lecturas, cuatro variantes · medido el {date}',
    queries: 'queries DB',
    free: 'respuestas sin origen',
    labels: {
      'no-cache': 'Sin cache',
      dataloader: 'DataLoader por request',
      redis: 'DataLoader + Redis',
      'edge-apq': 'Redis + APQ GET + cache HTTP',
    },
    note: 'El arm edge también cambia dónde ocurre el hit: las repeticiones no llegan al proceso GraphQL.',
  },
};

export function renderCacheMatrixSvg(matrix, lang = 'en', mobile = false) {
  const copy = matrixCopy[lang] ?? matrixCopy.en;
  const width = mobile ? 390 : 920;
  const height = mobile ? 560 : 420;
  const labelX = mobile ? 20 : 28;
  const barX = mobile ? 20 : 250;
  const maxWidth = mobile ? width - 96 : width - barX - 105;
  const firstY = mobile ? 132 : 116;
  const rowGap = mobile ? 86 : 60;
  const maxValue = Math.max(...matrix.arms.map((arm) => arm.dbQueries));
  const scale = maxWidth / maxValue;
  const measured = (mobile ? copy.mobileSubtitle : copy.subtitle).replace('{date}', dateOf(matrix));

  let body = text(labelX, 38, copy.title, { size: mobile ? 17 : 21, weight: 760 });
  body += text(labelX, 62, measured, { size: mobile ? 11.5 : 12.5, fill: COLORS.muted });
  body += text(labelX, 91, copy.queries, { size: 11, fill: COLORS.muted, weight: 700 });

  const tickStep = maxValue > 40 ? 20 : 10;
  for (let tick = 0; tick <= maxValue; tick += tickStep) {
    const x = barX + tick * scale;
    body += `<line x1="${x}" y1="${firstY - 18}" x2="${x}" y2="${height - 55}" stroke="${COLORS.grid}"/>`;
    body += text(x, height - 38, tick, { size: 11, fill: COLORS.muted, anchor: 'middle' });
  }

  matrix.arms.forEach((arm, index) => {
    const y = firstY + index * rowGap;
    const barWidth = Math.max(2, arm.dbQueries * scale);
    const label = copy.labels[arm.id] ?? arm.id;
    if (mobile) {
      body += text(labelX, y - 10, label, { size: 12.5, weight: 700 });
    } else {
      body += text(barX - 14, y + 16, label, { size: 12.5, weight: 700, anchor: 'end' });
    }
    body += `<rect x="${barX}" y="${y}" width="${barWidth}" height="24" rx="6" fill="${index === 0 ? COLORS.red : index === 1 ? COLORS.orange : index === 2 ? COLORS.teal : COLORS.blue}"/>`;
    body += text(barX + barWidth + 8, y + 17, `${arm.dbQueries}`, { size: 12.5, weight: 760 });
    body += text(barX, y + (mobile ? 45 : 44), `${arm.originFreeResponses}/12 ${copy.free} · p95 ${decimal(arm.latencyMs.p95, lang)} ms`, {
      size: mobile ? 11.5 : 11,
      fill: COLORS.muted,
    });
    if (mobile) {
      body += text(width - 20, y - 10, arm.id, { size: 10.5, fill: COLORS.muted, anchor: 'end' });
    }
  });

  body += `<rect x="18" y="${height - (mobile ? 48 : 30)}" width="${width - 36}" height="1" fill="${COLORS.grid}"/>`;
  if (mobile) {
    wrapText(copy.note, 47).slice(0, 2).forEach((line, index) => {
      body += text(width / 2, height - 28 + index * 15, line, { size: 10.2, fill: COLORS.muted, anchor: 'middle' });
    });
  } else {
    body += text(width / 2, height - 10, copy.note, { size: 11, fill: COLORS.muted, anchor: 'middle' });
  }
  return svg(width, height, copy.title, body);
}

const timelineCopy = {
  en: {
    title: 'Invalidation does not propagate by itself',
    subtitle: 'Price mutation at t=0 · samples every 100 ms · measured {date}',
    server: 'server',
    edge: 'edge',
    fresh: 'fresh',
    stale: 'stale',
    labels: { ttl: 'TTL only', event: 'event', versioned: 'versioned' },
    note: 'Server invalidation can be immediate while the shared HTTP cache still serves the old response until its own TTL expires.',
    mobileNote: 'Server invalidation can be immediate; the HTTP cache still waits for its own TTL.',
  },
  es: {
    title: 'La invalidación no se propaga sola',
    subtitle: 'Mutación de precio en t=0 · muestras cada 100 ms · medido el {date}',
    server: 'servidor',
    edge: 'edge',
    fresh: 'fresco',
    stale: 'obsoleto',
    labels: { ttl: 'Solo TTL', event: 'evento', versioned: 'versionada' },
    note: 'La invalidación del servidor puede ser inmediata mientras la cache HTTP compartida sigue sirviendo la respuesta vieja hasta su propio TTL.',
    mobileNote: 'El servidor puede invalidar al instante; la cache HTTP espera su propio TTL.',
  },
};

function laneSegments(samples, layer, maxMs) {
  const sorted = [...samples].sort((a, b) => a.elapsedMs - b.elapsedMs);
  return sorted.map((sample, index) => {
    const end = index + 1 < sorted.length ? sorted[index + 1].elapsedMs : maxMs;
    return {
      start: sample.elapsedMs,
      end,
      fresh: sample[layer].fresh,
    };
  });
}

export function renderInvalidationTimelineSvg(invalidation, lang = 'en', mobile = false) {
  const copy = timelineCopy[lang] ?? timelineCopy.en;
  const width = mobile ? 390 : 920;
  const height = mobile ? 640 : 450;
  const chartX = mobile ? 90 : 150;
  const chartWidth = width - chartX - (mobile ? 24 : 70);
  const firstY = mobile ? 152 : 124;
  const laneHeight = mobile ? 20 : 22;
  const laneGap = mobile ? 30 : 29;
  const strategyGap = mobile ? 106 : 82;
  const maxMs = Math.max(...invalidation.strategies.flatMap((strategy) => strategy.samples.map((sample) => sample.elapsedMs)), 2500);
  const scale = chartWidth / maxMs;
  const tickStep = mobile ? 1000 : 500;

  let body = text(22, 38, copy.title, { size: mobile ? 16.5 : 21, weight: 760 });
  body += text(22, 62, copy.subtitle.replace('{date}', dateOf(invalidation)), { size: mobile ? 10.8 : 12.5, fill: COLORS.muted });
  if (mobile) {
    body += `<rect x="22" y="80" width="10" height="10" rx="2" fill="${COLORS.green}"/>`;
    body += text(38, 89, copy.fresh, { size: 11, fill: COLORS.muted });
    body += `<rect x="94" y="80" width="10" height="10" rx="2" fill="${COLORS.red}"/>`;
    body += text(110, 89, copy.stale, { size: 11, fill: COLORS.muted });
  } else {
    body += `<rect x="${width - 205}" y="28" width="10" height="10" rx="2" fill="${COLORS.green}"/>`;
    body += text(width - 190, 37, copy.fresh, { size: 11, fill: COLORS.muted });
    body += `<rect x="${width - 116}" y="28" width="10" height="10" rx="2" fill="${COLORS.red}"/>`;
    body += text(width - 101, 37, copy.stale, { size: 11, fill: COLORS.muted });
  }

  for (let tick = 0; tick <= maxMs; tick += tickStep) {
    const x = chartX + tick * scale;
    body += `<line x1="${x}" y1="${firstY - 20}" x2="${x}" y2="${height - 78}" stroke="${COLORS.grid}"/>`;
    body += text(x, height - 60, fmtMs(tick, lang), { size: mobile ? 9.5 : 11, fill: COLORS.muted, anchor: 'middle' });
  }

  invalidation.strategies.forEach((strategy, strategyIndex) => {
    const baseY = firstY + strategyIndex * strategyGap;
    body += text(22, baseY - 9, copy.labels[strategy.id] ?? strategy.id, {
      size: mobile ? 12 : 12.5,
      weight: 760,
    });
    ['server', 'edge'].forEach((layer, layerIndex) => {
      const y = baseY + 8 + layerIndex * laneGap;
      body += text(chartX - 9, y + laneHeight - 6, copy[layer], { size: 10.5, fill: COLORS.muted, anchor: 'end' });
      for (const segment of laneSegments(strategy.samples, layer, maxMs)) {
        const x = chartX + segment.start * scale;
        const segmentWidth = Math.max(1, (segment.end - segment.start) * scale);
        body += `<rect x="${x}" y="${y}" width="${segmentWidth}" height="${laneHeight}" fill="${segment.fresh ? COLORS.green : COLORS.red}" opacity="0.9"/>`;
      }
    });
  });

  body += `<rect x="18" y="${height - 48}" width="${width - 36}" height="1" fill="${COLORS.grid}"/>`;
  if (mobile) {
    wrapText(copy.mobileNote ?? copy.note, 48).slice(0, 2).forEach((line, index) => {
      body += text(width / 2, height - 29 + index * 15, line, { size: 9.8, fill: COLORS.muted, anchor: 'middle' });
    });
  } else {
    body += text(width / 2, height - 13, copy.note, { size: 10.8, fill: COLORS.muted, anchor: 'middle' });
  }
  return svg(width, height, copy.title, body);
}

const contractCopy = {
  en: {
    title: 'A cache key is a security boundary',
    subtitle: 'Dimensions used by the reproducible lab operation-result key · generated {date}',
    mobileSubtitle: 'Lab operation-result key dimensions · generated {date}',
    include: 'Include deliberately',
    exclude: 'Never put in the key',
    includeNote: 'Normalize and hash these dimensions. If any one changes, sharing is impossible.',
    excludeNote: 'Secrets and unbounded input do not belong in keys or logs. Identity belongs as an opaque private id, not as a token.',
  },
  es: {
    title: 'Una cache key es una frontera de seguridad',
    subtitle: 'Dimensiones de la key de resultado de operación del laboratorio · generado el {date}',
    mobileSubtitle: 'Dimensiones de la key del laboratorio · generado el {date}',
    include: 'Incluir deliberadamente',
    exclude: 'Nunca entra en la key',
    includeNote: 'Normaliza y hashea estas dimensiones. Si cambia una, ya no hay compartición segura.',
    excludeNote: 'Los secretos y el input sin acotar no van en keys ni logs. La identidad va como private id opaco, no como token.',
  },
};

export function renderCacheKeyContractSvg(contract, lang = 'en', mobile = false) {
  const copy = contractCopy[lang] ?? contractCopy.en;
  const width = mobile ? 390 : 920;
  const height = mobile ? 650 : 490;
  const boxWidth = mobile ? width - 44 : (width - 82) / 2;
  const boxHeight = mobile ? [274, 236] : [320, 320];
  const boxes = mobile
    ? [
      { x: 22, y: 98, height: boxHeight[0], items: contract.included, title: copy.include, color: COLORS.teal, note: copy.includeNote },
      { x: 22, y: 392, height: boxHeight[1], items: contract.excluded, title: copy.exclude, color: COLORS.red, note: copy.excludeNote },
    ]
    : [
      { x: 28, y: 108, height: boxHeight[0], items: contract.included, title: copy.include, color: COLORS.teal, note: copy.includeNote },
      { x: 56 + boxWidth, y: 108, height: boxHeight[1], items: contract.excluded, title: copy.exclude, color: COLORS.red, note: copy.excludeNote },
    ];

  let body = text(24, 39, copy.title, { size: mobile ? 17 : 21, weight: 760 });
  body += text(24, 64, (mobile ? copy.mobileSubtitle : copy.subtitle).replace('{date}', dateOf(contract)), { size: mobile ? 10.8 : 12.5, fill: COLORS.muted });

  for (const box of boxes) {
    body += `<rect x="${box.x}" y="${box.y}" width="${boxWidth}" height="${box.height}" rx="12" fill="${COLORS.card}" stroke="${COLORS.grid}"/>`;
    body += `<rect x="${box.x}" y="${box.y}" width="5" height="${box.height}" rx="2" fill="${box.color}"/>`;
    body += text(box.x + 18, box.y + 31, box.title, { size: mobile ? 13 : 14, weight: 760, fill: box.color });
    box.items.forEach((item, index) => {
      const itemY = box.y + 61 + index * (mobile ? 23 : 27);
      body += `<circle cx="${box.x + 24}" cy="${itemY - 4}" r="3.5" fill="${box.color}"/>`;
      body += text(box.x + 36, itemY, item, { size: mobile ? 11.2 : 12.2, fill: COLORS.ink });
    });
    const noteTop = box.y + box.height - (mobile ? 58 : 68);
    body += `<line x1="${box.x + 16}" y1="${noteTop}" x2="${box.x + boxWidth - 16}" y2="${noteTop}" stroke="${COLORS.grid}"/>`;
    wrapText(box.note, mobile ? 43 : 58).slice(0, mobile ? 3 : 2).forEach((line, index) => {
      body += text(box.x + 18, noteTop + 17 + index * (mobile ? 13 : 15), line, {
        size: mobile ? 9.4 : 10.4,
        fill: COLORS.muted,
      });
    });
  }

  return svg(width, height, copy.title, body);
}
