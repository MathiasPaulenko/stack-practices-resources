import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';

export const ROOT = process.cwd();
export const TMP_ROOT = path.join(ROOT, '.tmp');

export const BASELINE_COMPONENT = `export function ScenarioComponent() {
  return (
    <div className="scenario-card">
      <span>Ready</span>
    </div>
  );
}
`;

export const CHANGED_COMPONENT = `export function ScenarioComponent() {
  return (
    <div className="scenario-card scenario-card--warning">
      <strong>Ready</strong>
    </div>
  );
}
`;

export const SNAPSHOT_TEST = `import { render } from '@testing-library/react';
import { expect, test } from 'vitest';

import { ScenarioComponent } from './ScenarioComponent.jsx';

test('scenario snapshot', () => {
  const { asFragment } = render(<ScenarioComponent />);
  expect(asFragment()).toMatchSnapshot();
});
`;

export const OBSOLETE_TEST = `import { expect, test } from 'vitest';

test('scenario no longer uses a snapshot', () => {
  expect('ready').toBe('ready');
});
`;

export const BASELINE_SNAPSHOT = `// Vitest Snapshot v1, https://vitest.dev/guide/snapshot.html

exports[\`scenario snapshot 1\`] = \`
<DocumentFragment>
  <div
    class="scenario-card"
  >
    <span>
      Ready
    </span>
  </div>
</DocumentFragment>
\`;
`;

export function resetTmpDir(name) {
  const dir = path.join(TMP_ROOT, name);
  fs.rmSync(dir, { recursive: true, force: true });
  fs.mkdirSync(dir, { recursive: true });
  return dir;
}

export function writeScenario(dir, { state }) {
  const component = state === 'changed' ? CHANGED_COMPONENT : BASELINE_COMPONENT;
  const testSource = state === 'obsolete' ? OBSOLETE_TEST : SNAPSHOT_TEST;

  fs.writeFileSync(path.join(dir, 'ScenarioComponent.jsx'), component, 'utf8');
  fs.writeFileSync(path.join(dir, 'Scenario.test.jsx'), testSource, 'utf8');

  if (state !== 'missing') {
    const snapshotDir = path.join(dir, '__snapshots__');
    fs.mkdirSync(snapshotDir, { recursive: true });
    fs.writeFileSync(
      path.join(snapshotDir, 'Scenario.test.jsx.snap'),
      BASELINE_SNAPSHOT,
      'utf8',
    );
  }
}

export function readIfExists(filePath) {
  return fs.existsSync(filePath) ? fs.readFileSync(filePath, 'utf8') : null;
}

export function snapshotPathFor(dir) {
  return path.join(dir, '__snapshots__', 'Scenario.test.jsx.snap');
}

function stripAnsi(value) {
  return value.replace(/\x1B\[[0-?]*[ -/]*[@-~]/g, '');
}

export function runVitest(testFile, { ci = false, update = null } = {}) {
  const vitestEntry = path.join(ROOT, 'node_modules', 'vitest', 'vitest.mjs');
  const relativeTest = path.relative(ROOT, testFile).replace(/\\/g, '/');
  const vitestArgs = ['run', '--config', 'vitest.scenario.config.ts', relativeTest];

  if (update) {
    vitestArgs.push(`--update=${update}`);
  }

  const env = { ...process.env, NO_COLOR: '1' };
  delete env.FORCE_COLOR;
  if (ci) {
    env.CI = 'true';
  } else {
    delete env.CI;
  }

  const result = spawnSync(process.execPath, [vitestEntry, ...vitestArgs], {
    cwd: ROOT,
    env,
    encoding: 'utf8',
  });

  const output = stripAnsi(`${result.stdout ?? ''}${result.stderr ?? ''}`)
    .replace(/(\(1 test(?: \| 1 failed)?\) )\d+ms/g, '$1<ms>')
    .replace(/(× scenario snapshot )\d+ms/g, '$1<ms>')
    .replace(/Start at\s+\d{1,2}:\d{2}:\d{2}/g, 'Start at <time>')
    .replace(/Duration\s+[\d.]+m?s \([^)]*\)/g, 'Duration <duration>')
    .split(ROOT.replace(/\\/g, '/'))
    .join('<project>');
  const command = `${ci ? 'CI=true ' : ''}npx vitest ${vitestArgs.join(' ')}`;
  const runnerCommand = `${process.execPath} ${vitestEntry} ${vitestArgs.join(' ')}`;

  return {
    command,
    runnerCommand,
    exitCode: result.status ?? 1,
    output,
    error: result.error ? String(result.error) : null,
  };
}

export function compactVitestOutput(output, maxLines = 18) {
  const interesting = output
    .split('\n')
    .map((line) => line.trimEnd())
    .filter((line) =>
      line.includes('Snapshots') ||
      line.includes('Test Files') ||
      line.includes('Tests') ||
      line.includes('FAIL') ||
      line.includes('SNAPSHOT') ||
      line.includes('snapshot') ||
      line.includes('obsolete') ||
      line.includes('updated') ||
      line.includes('written') ||
      line.includes('removed') ||
      line.includes('must be explicitly updated') ||
      line.includes('run with `--update`') ||
      line.includes('Snapshot Summary')
    );

  return interesting.slice(0, maxLines).join('\n');
}

function lcsTable(beforeLines, afterLines) {
  const table = Array.from({ length: beforeLines.length + 1 }, () =>
    Array(afterLines.length + 1).fill(0),
  );

  for (let i = beforeLines.length - 1; i >= 0; i -= 1) {
    for (let j = afterLines.length - 1; j >= 0; j -= 1) {
      table[i][j] = beforeLines[i] === afterLines[j]
        ? table[i + 1][j + 1] + 1
        : Math.max(table[i + 1][j], table[i][j + 1]);
    }
  }

  return table;
}

export function unifiedDiff(before, after, beforeName = 'before', afterName = 'after') {
  const beforeLines = before.split('\n');
  const afterLines = after.split('\n');
  const table = lcsTable(beforeLines, afterLines);
  const rows = [`--- ${beforeName}`, `+++ ${afterName}`, '@@'];
  let i = 0;
  let j = 0;

  while (i < beforeLines.length && j < afterLines.length) {
    if (beforeLines[i] === afterLines[j]) {
      rows.push(` ${beforeLines[i]}`);
      i += 1;
      j += 1;
    } else if (table[i + 1][j] >= table[i][j + 1]) {
      rows.push(`-${beforeLines[i]}`);
      i += 1;
    } else {
      rows.push(`+${afterLines[j]}`);
      j += 1;
    }
  }

  while (i < beforeLines.length) {
    rows.push(`-${beforeLines[i]}`);
    i += 1;
  }
  while (j < afterLines.length) {
    rows.push(`+${afterLines[j]}`);
    j += 1;
  }

  return `${rows.join('\n')}\n`;
}

function installedVersion(packageName) {
  const packageJsonPath = path.join(
    ROOT,
    'node_modules',
    ...packageName.split('/'),
    'package.json',
  );
  return JSON.parse(fs.readFileSync(packageJsonPath, 'utf8')).version;
}

export function artifactHeader() {
  return {
    generatedAt: new Date().toISOString(),
    platform: process.platform,
    node: process.version,
    vitest: installedVersion('vitest'),
    react: installedVersion('react'),
    testingLibraryReact: installedVersion('@testing-library/react'),
  };
}
