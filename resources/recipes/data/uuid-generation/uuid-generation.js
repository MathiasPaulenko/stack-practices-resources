// UUID generation examples: v4, v7, ULID, NanoID.
// Companion to https://stackpractices.com/recipes/uuid-generation/
// Requires: npm install uuid ulid nanoid

import { v4 as uuidv4, v7 as uuidv7 } from 'uuid';
import { ulid } from 'ulid';
import { nanoid } from 'nanoid';

console.log('v4:', uuidv4());
console.log('v7:', uuidv7());   // first 48 bits = Unix ms timestamp -> time-sortable
console.log('ULID:', ulid());   // 26 chars, Crockford base32, URL-safe
console.log('NanoID:', nanoid());      // 21 chars, similar collision resistance to v4
console.log('NanoID short:', nanoid(10));
