#!/usr/bin/env node
const { Command, InvalidArgumentError } = require('commander');

function positiveInt(value) {
  const parsed = Number(value);
  if (!Number.isInteger(parsed) || parsed < 1) {
    throw new InvalidArgumentError(`invalid positive integer: ${value}`);
  }
  return parsed;
}

function buildProgram() {
  const program = new Command();

  program
    .name('filex')
    .description('Transform text files.')
    .version('filex 1.0.0', '--version', 'print the version')
    .showHelpAfterError();

  program
    .command('convert')
    .description('copy text with transformations')
    .argument('<input>', "input file, or '-' for stdin")
    .option('-o, --output <path>', 'output file', '-')
    .option('--count <n>', 'repeat count', positiveInt, 1)
    .option('--uppercase', 'uppercase the text', false)
    .option('--verbose', 'write diagnostics', false)
    .showHelpAfterError()
    .allowExcessArguments(false)
    .action((input, options) => {
      console.log(
        `command=convert input=${input} output=${options.output} ` +
          `count=${options.count} uppercase=${options.uppercase} verbose=${options.verbose}`,
      );
    });

  program
    .command('validate')
    .description('check text shape')
    .argument('<input>', "input file, or '-' for stdin")
    .option('--strict', 'reject trailing whitespace', false)
    .showHelpAfterError()
    .allowExcessArguments(false)
    .action((input, options) => {
      console.log(`command=validate input=${input} strict=${options.strict}`);
    });

  return program;
}

if (require.main === module) {
  buildProgram().parse();
}

module.exports = { buildProgram, positiveInt };
