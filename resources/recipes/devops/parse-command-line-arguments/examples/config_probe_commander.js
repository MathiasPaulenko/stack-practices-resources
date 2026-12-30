#!/usr/bin/env node
const fs = require('node:fs');
const { Command } = require('commander');

const DEFAULT_OUTPUT = '-';

function readProperties(path) {
  if (!path || !fs.existsSync(path)) {
    return {};
  }

  const values = {};
  for (const rawLine of fs.readFileSync(path, 'utf8').split(/\r?\n/)) {
    const line = rawLine.trim();
    if (!line || line.startsWith('#')) {
      continue;
    }
    const separator = line.indexOf('=');
    if (separator !== -1) {
      values[line.slice(0, separator).trim()] = line.slice(separator + 1).trim();
    }
  }
  return values;
}

function resolveOutput(cliOutput, configPath) {
  if (cliOutput !== undefined) {
    return { output: cliOutput, source: 'cli' };
  }

  const envOutput = process.env.FILEX_OUTPUT;
  if (envOutput) {
    return { output: envOutput, source: 'env' };
  }

  const configOutput = readProperties(configPath).output;
  if (configOutput) {
    return { output: configOutput, source: 'config' };
  }

  return { output: DEFAULT_OUTPUT, source: 'default' };
}

function buildProgram() {
  return new Command()
    .name('config-probe')
    .option('--output <path>', 'explicit output path')
    .option('--config <path>', 'properties file')
    .allowExcessArguments(false)
    .action((options) => {
      const { output, source } = resolveOutput(options.output, options.config);
      console.log(`output=${output} source=${source}`);
    });
}

if (require.main === module) {
  buildProgram().parse();
}

module.exports = { buildProgram, readProperties, resolveOutput };
