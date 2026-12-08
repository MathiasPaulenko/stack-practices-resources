import fs from 'node:fs';
import path from 'node:path';
import { parse as parseYaml } from 'yaml';
import { z } from 'zod';

const databaseSchema = z.object({
  host: z.string().min(1),
  port: z.number().int().min(1).max(65535),
  username: z.string().min(1),
  password: z.string().min(8),
}).strict();

const configSchema = z.object({
  appName: z.string().min(1),
  version: z.string(),
  country: z.string().length(2),
  environment: z.enum(['dev', 'staging', 'prod']).default('dev'),
  debug: z.boolean().default(false),
  allowedOrigins: z.array(z.string()).default([]),
  database: databaseSchema,
}).strict();

const fixture = process.argv[2];
if (!fixture) {
  console.error('usage: node validate_config.js <fixture>');
  process.exit(64);
}

const name = path.basename(fixture);
let raw;
try {
  const text = fs.readFileSync(fixture, 'utf8');
  raw = fixture.endsWith('.json') ? JSON.parse(text) : parseYaml(text);
} catch (error) {
  const payload = { validator: 'javascript-zod-strict', fixture: name, status: 'parse-error', errors: [{ path: '', type: error.name, message: error.message }] };
  console.log(`RESULT_JSON=${JSON.stringify(payload)}`);
  console.log(`PARSE_ERROR ${error.name}: ${error.message}`);
  process.exit(2);
}

const result = configSchema.safeParse(raw);
if (!result.success) {
  const errors = result.error.issues.map((issue) => {
    const issuePath = issue.path.join('.') || '(root)';
    console.log(`ERROR path=${issuePath} code=${issue.code} msg=${issue.message}`);
    return { path: issuePath, type: issue.code, message: issue.message };
  });
  const payload = { validator: 'javascript-zod-strict', fixture: name, status: 'invalid', errors };
  console.log(`RESULT_JSON=${JSON.stringify(payload)}`);
  console.log(`STATUS=invalid errors=${errors.length}`);
  process.exit(1);
}

console.log(`STATUS=valid appName=${result.data.appName} port=${result.data.database.port}`);
const payload = { validator: 'javascript-zod-strict', fixture: name, status: 'valid', errors: [], config: result.data };
console.log(`RESULT_JSON=${JSON.stringify(payload)}`);
