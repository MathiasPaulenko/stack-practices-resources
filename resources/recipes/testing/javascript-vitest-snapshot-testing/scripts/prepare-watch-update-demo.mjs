import path from 'node:path';

import { resetTmpDir, ROOT, writeScenario } from './scenario-utils.mjs';

const dir = resetTmpDir('watch-update-demo');
writeScenario(dir, { state: 'changed' });

console.log(`prepared changed snapshot fixture in ${path.relative(ROOT, dir)}`);
