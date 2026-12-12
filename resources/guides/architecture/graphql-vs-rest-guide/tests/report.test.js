import { describe, it, expect } from 'vitest';

describe('measurement report artifacts', () => {
  it('serializes the measured arms to a stable CSV dataset', async () => {
    const reportModule = await import('../report.mjs').catch(() => null);
    expect(reportModule, 'report.mjs should export measurementsToCsv').not.toBeNull();

    const csv = reportModule.measurementsToCsv({
      arms: [{
        id: 'graphql-batched-proxy',
        method: 'POST',
        browserRequests: 1,
        downstreamRestRequests: 2,
        browserRequestBytes: 192,
        responseBytes: 753,
        postsRendered: 10,
      }],
    });

    const lines = csv.trim().split('\n');
    expect(lines[0]).toBe('arm,method,browser_requests,downstream_rest_requests,browser_request_bytes,response_bytes,posts_rendered');
    expect(lines[1]).toBe('graphql-batched-proxy,POST,1,2,192,753,10');
  });
});


describe('fan-out evidence chart', () => {
  it('renders the measured browser and downstream request counts as SVG', async () => {
    const chartModule = await import('../chart.mjs').catch(() => null);
    expect(chartModule, 'chart.mjs should export renderFanoutChart').not.toBeNull();

    const svg = chartModule.renderFanoutChart({
      methodology: { generatedAt: '2026-12-12T11:18:37.064Z' },
      arms: [
        { id: 'rest-resource-orchestration', browserRequests: 11, downstreamRestRequests: 0 },
        { id: 'graphql-naive-proxy', browserRequests: 1, downstreamRestRequests: 11 },
        { id: 'graphql-batched-proxy', browserRequests: 1, downstreamRestRequests: 2 },
      ],
    }, 'en', false);

    expect(svg).toContain('<svg');
    expect(svg).toContain('REST resource endpoints');
    expect(svg).toContain('browser → API');
    expect(svg).toContain('API layer → REST');
    expect(svg).toContain('11');
  });

  it('localizes request-count annotations in Spanish charts', async () => {
    const chartModule = await import('../chart.mjs');
    const result = {
      methodology: { generatedAt: '2026-12-12T11:18:37.064Z' },
      arms: [
        { id: 'rest-resource-orchestration', browserRequests: 11, downstreamRestRequests: 0 },
      ],
    };

    const desktop = chartModule.renderFanoutChart(result, 'es', false);
    const mobile = chartModule.renderFanoutChart(result, 'es', true);

    expect(desktop).toContain('11 solicitudes HTTP contadas');
    expect(desktop).not.toContain('counted HTTP requests');
    expect(mobile).toContain('11 en total');
  });

  it('labels the measured REST BFF facade arm', async () => {
    const chartModule = await import('../chart.mjs');
    const result = {
      methodology: { generatedAt: '2026-12-12T11:18:37.064Z' },
      arms: [
        { id: 'rest-bff-facade', browserRequests: 1, downstreamRestRequests: 2 },
      ],
    };

    expect(chartModule.renderFanoutChart(result, 'en', false)).toContain('REST BFF facade');
    expect(chartModule.renderFanoutChart(result, 'es', false)).toContain('Fachada BFF REST');
  });

  it('keeps chart text legible at article width', async () => {
    const chartModule = await import('../chart.mjs');
    const result = {
      methodology: { generatedAt: '2026-12-12T11:18:37.064Z' },
      arms: [
        { id: 'rest-resource-orchestration', browserRequests: 11, downstreamRestRequests: 0 },
      ],
    };

    const desktop = chartModule.renderFanoutChart(result, 'en', false);
    const mobile = chartModule.renderFanoutChart(result, 'en', true);
    const fontSizes = (svg) => [...svg.matchAll(/font-size="([0-9.]+)"/g)].map((match) => Number(match[1]));

    expect(mobile).toContain('width="360"');
    expect(Math.min(...fontSizes(desktop))).toBeGreaterThanOrEqual(11);
    expect(Math.min(...fontSizes(mobile))).toBeGreaterThanOrEqual(11);
  });
});


describe('terminal evidence capture', () => {
  it('keeps a mobile capture large enough to read at article width', async () => {
    const { existsSync, readFileSync } = await import('node:fs');
    const tapeUrl = new URL('../graphql-vs-rest-demo-mobile.tape', import.meta.url);
    const pngUrl = new URL('../results/graphql-rest-demo-terminal-mobile.png', import.meta.url);

    expect(existsSync(tapeUrl), 'mobile tape should exist').toBe(true);
    expect(existsSync(pngUrl), 'mobile terminal capture should exist').toBe(true);

    const tape = readFileSync(tapeUrl, 'utf8');
    expect(tape).toContain('Set Width 600');
    expect(tape).toContain('Set Height 820');
    expect(tape).toContain('Set FontSize 18');
    expect(tape).toContain('npm run demo:mobile');

    const png = readFileSync(pngUrl);
    expect(png.readUInt32BE(16)).toBe(600);
    expect(png.readUInt32BE(20)).toBe(820);
  });
});


describe('APQ byte anatomy chart', () => {
  it('renders the measured POST and persisted-GET byte breakdown as localized SVG', async () => {
    const chartModule = await import('../chart.mjs').catch(() => null);
    expect(chartModule, 'chart.mjs should export renderApqByteChart').not.toBeNull();

    const apq = {
      byteAnatomy: {
        normalPost: {
          totalBytes: 192,
          parts: [
            { id: 'target', label: 'target /', bytes: 1 },
            { id: 'body', label: 'JSON body', bytes: 191 },
          ],
        },
        persistedGet: {
          totalBytes: 215,
          parts: [
            { id: 'path', label: '/?', bytes: 2 },
            { id: 'operationName', label: 'operationName', bytes: 24 },
            { id: 'variables', label: 'variables', bytes: 32 },
            { id: 'extensions', label: 'APQ extensions', bytes: 155 },
            { id: 'separators', label: '& separators', bytes: 2 },
          ],
        },
      },
    };

    const en = chartModule.renderApqByteChart({ apq }, 'en', false);
    const es = chartModule.renderApqByteChart({ apq }, 'es', true);

    expect(en).toContain('<svg');
    expect(en).toContain('APQ extensions');
    expect(en).toContain('192');
    expect(en).toContain('215');
    expect(es).toContain('extensiones APQ');
    expect(es).not.toContain('APQ extensions');
  });

  it('keeps checked-in APQ chart artifacts in both languages and form factors', async () => {
    const { existsSync, readFileSync } = await import('node:fs');
    for (const name of [
      'graphql-rest-apq-bytes.svg',
      'graphql-rest-apq-bytes-mobile.svg',
      'graphql-rest-apq-bytes.es.svg',
      'graphql-rest-apq-bytes-mobile.es.svg',
    ]) {
      const fileUrl = new URL(`../results/${name}`, import.meta.url);
      expect(existsSync(fileUrl), `${name} should exist`).toBe(true);
      expect(readFileSync(fileUrl, 'utf8')).toContain('<svg');
    }
  });
});
