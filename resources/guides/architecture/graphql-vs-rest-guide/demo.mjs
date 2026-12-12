import { measureExperiment } from './measure.mjs';
import { formatDemo } from './demo-format.mjs';

const result = await measureExperiment();
process.stdout.write(formatDemo(result, { narrow: process.argv.includes('--narrow') }));
