import { describe, it, expect } from 'vitest';

describe('measurement report artifacts', () => {
  it('serializes the four arms to a stable CSV dataset', async () => {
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
    expect(svg).toContain('GraphQL → REST');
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
    expect(tape).toContain('Set Height 650');
    expect(tape).toContain('Set FontSize 18');

    const png = readFileSync(pngUrl);
    expect(png.readUInt32BE(16)).toBe(600);
    expect(png.readUInt32BE(20)).toBe(650);
  });
});
