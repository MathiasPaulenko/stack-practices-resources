import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { measureExperiment } from '../measure.mjs';
import { writeMeasurementArtifacts } from '../report.mjs';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const result = await measureExperiment();
await writeMeasurementArtifacts(result, path.join(root, 'results'));

for (const arm of result.arms) {
  console.log(`${arm.id}: browser=${arm.browserRequests}, downstream=${arm.downstreamRestRequests}, requestBytes=${arm.browserRequestBytes}, responseBytes=${arm.responseBytes}`);
}
console.log(`apq: ${result.apq.missCode} -> registration ${result.apq.registrationStatus} -> hit ${result.apq.hitStatus}`);
