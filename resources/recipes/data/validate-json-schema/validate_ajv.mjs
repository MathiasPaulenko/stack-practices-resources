// Validate a JSON document against a JSON Schema with Ajv.
//
// Usage:
//   npm install
//   node validate_ajv.mjs [document.json] [schema.json]

import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import Ajv from 'ajv';
import addFormats from 'ajv-formats';

const dataDir = join(dirname(fileURLToPath(import.meta.url)), 'data');
const documentPath = process.argv[2] ?? join(dataDir, 'user_valid.json');
const schemaPath = process.argv[3] ?? join(dataDir, 'user_schema.json');

const schema = JSON.parse(readFileSync(schemaPath, 'utf8'));
const document = JSON.parse(readFileSync(documentPath, 'utf8'));

// allErrors reports every violation at once; ajv-formats enforces "format".
const ajv = new Ajv({ allErrors: true });
addFormats(ajv);

// Compile once and reuse the validator in real applications.
const validate = ajv.compile(schema);
const valid = validate(document);

const name = documentPath.split(/[\\/]/).pop();
if (valid) {
  console.log(`${name}: valid`);
  process.exit(0);
}

console.log(`${name}: ${validate.errors.length} error(s)`);
for (const error of validate.errors) {
  const path = error.instancePath || '<root>';
  console.log(`  - ${path}: ${error.message}`);
}
process.exit(1);
