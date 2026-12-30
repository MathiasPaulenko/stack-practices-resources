#!/usr/bin/env node
const fs = require('node:fs');
const { Command, InvalidArgumentError } = require('commander');

function positiveInt(value) {
  const parsed = Number(value);
  if (!Number.isInteger(parsed) || parsed < 1) {
    throw new InvalidArgumentError(`invalid positive integer: ${value}`);
  }
  return parsed;
}

function fsDetail(error) {
  const messages = {
    ENOENT: 'no such file or directory',
    EACCES: 'permission denied',
    EISDIR: 'is a directory',
    ENOTDIR: 'not a directory',
  };
  return messages[error.code] || error.message;
}

function readInput(source) {
  if (source === '-') {
    return fs.readFileSync(0, 'utf8');
  }
  try {
    return fs.readFileSync(source, 'utf8');
  } catch (error) {
    throw new Error(`cannot read ${source}: ${fsDetail(error)}`);
  }
}

function writeOutput(target, text) {
  const byteCount = Buffer.byteLength(text, 'utf8');
  if (target === '-') {
    process.stdout.write(text);
    return byteCount;
  }
  try {
    fs.writeFileSync(target, text, 'utf8');
  } catch (error) {
    throw new Error(`cannot write ${target}: ${fsDetail(error)}`);
  }
  return byteCount;
}

function convert(input, options) {
  let text;
  try {
    text = readInput(input);
  } catch (error) {
    console.error(`filex: error: ${error.message}`);
    return 3;
  }

  if (options.uppercase) {
    text = text.toUpperCase();
  }
  const rendered = text.repeat(options.count);

  let byteCount;
  try {
    byteCount = writeOutput(options.output, rendered);
  } catch (error) {
    console.error(`filex: error: ${error.message}`);
    return 3;
  }

  if (options.verbose) {
    console.error(`read=${input} write=${options.output} bytes=${byteCount}`);
  }
  return 0;
}

function validate(input, options) {
  let text;
  try {
    text = readInput(input);
  } catch (error) {
    console.error(`filex: error: ${error.message}`);
    return 3;
  }

  const lines = text.replace(/\r\n/g, '\n').split('\n');
  if (lines.length > 0 && lines[lines.length - 1] === '') {
    lines.pop();
  }
  if (!text.trim()) {
    console.error('filex: error: input is empty');
    return 3;
  }
  if (options.strict && lines.some((line) => line !== line.trimEnd())) {
    console.error('filex: error: trailing whitespace in strict mode');
    return 3;
  }

  console.log(`valid=true lines=${lines.length}`);
  return 0;
}

function buildProgram() {
  const program = new Command();

  program
    .name('filex')
    .description('Transform and validate UTF-8 text files.')
    .version('filex 1.0.0', '--version', 'print the version')
    .showHelpAfterError();

  program
    .command('convert')
    .description('copy text while applying simple transformations')
    .argument('<input>', "input file, or '-' for stdin")
    .option('-o, --output <path>', "output file, or '-' for stdout", '-')
    .option('--count <n>', 'repeat the input N times', positiveInt, 1)
    .option('--uppercase', 'uppercase the text', false)
    .option('--verbose', 'write diagnostics to stderr', false)
    .showHelpAfterError()
    .allowExcessArguments(false)
    .action((input, options) => {
      process.exitCode = convert(input, options);
    });

  program
    .command('validate')
    .description('check text shape')
    .argument('<input>', "input file, or '-' for stdin")
    .option('--strict', 'reject trailing whitespace', false)
    .showHelpAfterError()
    .allowExcessArguments(false)
    .action((input, options) => {
      process.exitCode = validate(input, options);
    });

  return program;
}

if (require.main === module) {
  buildProgram().parse();
}

module.exports = { buildProgram, positiveInt };
