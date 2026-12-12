import { mkdir, writeFile } from 'node:fs/promises';
import path from 'node:path';

const HEADER = 'arm,method,browser_requests,downstream_rest_requests,browser_request_bytes,response_bytes,posts_rendered';

export function measurementsToCsv({ arms }) {
  const rows = arms.map((arm) => [
    arm.id,
    arm.method,
    arm.browserRequests,
    arm.downstreamRestRequests,
    arm.browserRequestBytes,
    arm.responseBytes,
    arm.postsRendered,
  ].join(','));
  return `${HEADER}\n${rows.join('\n')}\n`;
}

export async function writeMeasurementArtifacts(result, outDir) {
  await mkdir(outDir, { recursive: true });
  await Promise.all([
    writeFile(path.join(outDir, 'graphql-vs-rest-measurements.json'), `${JSON.stringify(result, null, 2)}\n`),
    writeFile(path.join(outDir, 'graphql-vs-rest-measurements.csv'), measurementsToCsv(result)),
  ]);
}
