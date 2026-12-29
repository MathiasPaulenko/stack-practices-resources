#!/usr/bin/env node
/** Minimal hash-based golden-master harness for line-oriented CLI programs. */

const { createHash } = require('node:crypto');
const { spawnSync } = require('node:child_process');
const fs = require('node:fs');

function runTarget(command, inputLine) {
  const result = spawnSync(command[0], command.slice(1), {
    input: `${inputLine}\n`,
    encoding: 'utf8',
  });
  if (result.status !== 0) {
    throw new Error(`target exited ${result.status}: ${String(result.stderr).trim()}`);
  }
  return result.stdout;
}

function digest(text) {
  return createHash('sha256').update(text, 'utf8').digest('hex');
}

function readInputs(path) {
  return fs.readFileSync(path, 'utf8').split(/\r?\n/).filter((line) => line.length > 0);
}

function capture(command, inputs) {
  return inputs.map((line) => `${digest(runTarget(command, line))}\t${line}`);
}

function verify(command, inputs, baselineLines) {
  const expected = new Map(baselineLines.map((line) => {
    const [hash, input] = line.split('\t');
    return [input, hash];
  }));
  const mismatches = [];
  for (const line of inputs) {
    const actual = digest(runTarget(command, line));
    if (!expected.has(line)) {
      mismatches.push(`${line}: missing from baseline`);
    } else if (actual !== expected.get(line)) {
      mismatches.push(`${line}: expected ${expected.get(line)}, got ${actual}`);
    }
  }
  return mismatches;
}

function main(argv) {
  const separator = argv.indexOf('--');
  if (argv.length < 5 || separator === -1) {
    console.error('usage: node golden-master.js capture|verify INPUTS BASELINE -- COMMAND [ARGS...]');
    return 2;
  }

  const [mode, inputsPath, baselinePath] = argv.slice(0, 3);
  const command = argv.slice(separator + 1);
  const inputs = readInputs(inputsPath);

  if (mode === 'capture') {
    fs.writeFileSync(baselinePath, `${capture(command, inputs).join('\n')}\n`, 'utf8');
    console.log(`captured ${inputs.length} cases`);
    return 0;
  }

  if (mode === 'verify') {
    const baselineLines = readInputs(baselinePath);
    const mismatches = verify(command, inputs, baselineLines);
    if (mismatches.length > 0) {
      console.error(mismatches.slice(0, 10).join('\n'));
      return 1;
    }
    console.log(`verified ${inputs.length} cases`);
    return 0;
  }

  console.error(`unknown mode: ${mode}`);
  return 2;
}

process.exitCode = main(process.argv.slice(2));
