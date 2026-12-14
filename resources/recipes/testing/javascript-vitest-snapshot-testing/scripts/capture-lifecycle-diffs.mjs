import fs from 'node:fs';
import path from 'node:path';

import {
  artifactHeader,
  readIfExists,
  resetTmpDir,
  ROOT,
  runVitest,
  snapshotPathFor,
  unifiedDiff,
  writeScenario,
} from './scenario-utils.mjs';

function writeArtifact(name, content) {
  const artifactPath = path.join(ROOT, 'artifacts', name);
  fs.mkdirSync(path.dirname(artifactPath), { recursive: true });
  fs.writeFileSync(artifactPath, content, 'utf8');
  console.log(`wrote ${path.relative(ROOT, artifactPath)}`);
}

function captureMismatchAndApproval() {
  const dir = resetTmpDir('lifecycle-mismatch');
  writeScenario(dir, { state: 'changed' });

  const snapPath = snapshotPathFor(dir);
  const before = readIfExists(snapPath);
  const failingRun = runVitest(path.join(dir, 'Scenario.test.jsx'), { ci: false });

  writeArtifact(
    'mismatch-diff.txt',
    `# Command: ${failingRun.command}\n# Exit code: ${failingRun.exitCode}\n\n${failingRun.output}`,
  );

  const updateRun = runVitest(path.join(dir, 'Scenario.test.jsx'), {
    ci: false,
    update: 'all',
  });
  const after = readIfExists(snapPath);

  writeArtifact(
    'approved-update.diff',
    `# Command: ${updateRun.command}\n# Exit code: ${updateRun.exitCode}\n\n${unifiedDiff(before ?? '', after ?? '', 'baseline .snap', 'approved .snap')}`,
  );
}

function captureInlineAutofill() {
  const dir = resetTmpDir('lifecycle-inline-autofill');
  const testPath = path.join(dir, 'InlineAutofill.test.jsx');
  const before = `import { expect, test } from 'vitest';

test('fills an empty inline snapshot', () => {
  expect({ status: 'ready', retries: 2 }).toMatchInlineSnapshot();
});
`;

  fs.writeFileSync(testPath, before, 'utf8');
  const run = runVitest(testPath, { ci: false });
  const after = readIfExists(testPath) ?? '';

  writeArtifact(
    'inline-autofill.diff',
    `# Command: ${run.command}\n# Exit code: ${run.exitCode}\n\n${unifiedDiff(before, after, 'test before first run', 'test after first run')}`,
  );
}

captureMismatchAndApproval();
captureInlineAutofill();

const provenance = {
  ...artifactHeader(),
  files: [
    'artifacts/mismatch-diff.txt',
    'artifacts/approved-update.diff',
    'artifacts/inline-autofill.diff',
  ],
  methodology: 'The mismatch fixture starts with a committed baseline and a changed component. The inline fixture starts with an empty toMatchInlineSnapshot() call. Both are regenerated under .tmp/ and never edit the canonical fixture. Project-local absolute paths and volatile runner timings are normalized in captured output.',
};
writeArtifact('lifecycle-provenance.json', `${JSON.stringify(provenance, null, 2)}\n`);
