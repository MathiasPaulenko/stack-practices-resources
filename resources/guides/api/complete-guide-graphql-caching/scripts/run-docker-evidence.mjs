import { spawnSync } from 'node:child_process';

function run(command, args) {
  const result = spawnSync(command, args, { stdio: 'inherit', shell: false });
  return result.status ?? 1;
}

run('docker', ['compose', 'down', '-v', '--remove-orphans']);
const status = run('docker', [
  'compose',
  'up',
  '--build',
  '--abort-on-container-exit',
  '--exit-code-from',
  'bench',
  'bench',
]);
const downStatus = run('docker', ['compose', 'down', '-v', '--remove-orphans']);

process.exit(status === 0 && downStatus === 0 ? 0 : 1);
