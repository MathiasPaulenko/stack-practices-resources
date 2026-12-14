import fs from 'node:fs';
import path from 'node:path';

import {
  artifactHeader,
  BASELINE_SNAPSHOT,
  compactVitestOutput,
  readIfExists,
  resetTmpDir,
  ROOT,
  runVitest,
  snapshotPathFor,
  writeScenario,
} from './scenario-utils.mjs';

const combinations = [
  { state: 'missing', ci: false, update: null, label: 'missing / local default' },
  { state: 'missing', ci: true, update: null, label: 'missing / CI default' },
  { state: 'missing', ci: false, update: 'new', label: 'missing / --update=new' },
  { state: 'missing', ci: false, update: 'all', label: 'missing / --update=all' },
  { state: 'missing', ci: false, update: 'none', label: 'missing / --update=none' },
  { state: 'changed', ci: false, update: null, label: 'changed / local default' },
  { state: 'changed', ci: true, update: null, label: 'changed / CI default' },
  { state: 'changed', ci: false, update: 'new', label: 'changed / --update=new' },
  { state: 'changed', ci: false, update: 'all', label: 'changed / --update=all' },
  { state: 'changed', ci: false, update: 'none', label: 'changed / --update=none' },
  { state: 'obsolete', ci: false, update: null, label: 'obsolete / local default' },
  { state: 'obsolete', ci: true, update: null, label: 'obsolete / CI default' },
  { state: 'obsolete', ci: false, update: 'new', label: 'obsolete / --update=new' },
  { state: 'obsolete', ci: false, update: 'all', label: 'obsolete / --update=all' },
  { state: 'obsolete', ci: false, update: 'none', label: 'obsolete / --update=none' },
];

function snapshotResult(before, after, state) {
  if (before === null && after !== null) return 'created';
  if (before !== null && after === null) return 'deleted';
  if (before !== null && after !== null && before !== after) return 'updated';
  if (before !== null && after !== null) return 'unchanged';
  return state === 'missing' ? 'absent' : 'unknown';
}

const results = combinations.map((scenario, index) => {
  const dir = resetTmpDir(`matrix-${index + 1}-${scenario.state}-${scenario.ci ? 'ci' : 'local'}-${scenario.update ?? 'default'}`);
  writeScenario(dir, scenario);

  const snapPath = snapshotPathFor(dir);
  const before = readIfExists(snapPath);
  const run = runVitest(path.join(dir, 'Scenario.test.jsx'), {
    ci: scenario.ci,
    update: scenario.update,
  });
  const after = readIfExists(snapPath);

  return {
    label: scenario.label,
    state: scenario.state,
    ci: scenario.ci,
    update: scenario.update ?? 'default',
    command: run.command,
    exitCode: run.exitCode,
    snapshot: snapshotResult(before, after, scenario.state),
    snapshotBytesBefore: before === null ? 0 : Buffer.byteLength(before),
    snapshotBytesAfter: after === null ? 0 : Buffer.byteLength(after),
    baselineMatchesFixture: before === null ? null : before === BASELINE_SNAPSHOT,
    excerpt: compactVitestOutput(run.output),
  };
});

const artifact = {
  ...artifactHeader(),
  methodology: 'Each row starts from a fresh copied fixture. Missing has no .snap file; changed has a baseline .snap and modified component output; obsolete has a .snap entry whose test no longer uses snapshots. Commands are equivalent to npx vitest run; the runner invokes the local vitest.mjs entry directly so the matrix works on Windows without a shell shim. NO_COLOR=1 and FORCE_COLOR is removed. Project-local absolute paths and volatile runner timings are normalized in captured output.',
  results,
};

const artifactPath = path.join(ROOT, 'artifacts', 'update-matrix.json');
fs.mkdirSync(path.dirname(artifactPath), { recursive: true });
fs.writeFileSync(artifactPath, `${JSON.stringify(artifact, null, 2)}\n`, 'utf8');
console.log(`wrote ${path.relative(ROOT, artifactPath)} (${results.length} rows)`);
