// UUID generation examples: v4, v7, ULID, NanoID, and timestamp inspection.
// Companion to https://stackpractices.com/recipes/uuid-generation/
// Requires Node.js 20+ and: npm install

import { v4 as uuidv4, v7 as uuidv7, validate, version } from 'uuid';
import { ulid } from 'ulid';
import { nanoid } from 'nanoid';

function uuid7TimestampMs(value) {
  if (!validate(value) || version(value) !== 7) {
    throw new Error('expected a UUIDv7');
  }
  return Number.parseInt(value.replaceAll('-', '').slice(0, 12), 16);
}

const v4 = uuidv4();
const v7 = uuidv7();

console.log('v4:', v4);
console.log('v7:', v7);
console.log('v7 timestamp ms:', uuid7TimestampMs(v7));
console.log('ULID:', ulid());
console.log('NanoID:', nanoid());
