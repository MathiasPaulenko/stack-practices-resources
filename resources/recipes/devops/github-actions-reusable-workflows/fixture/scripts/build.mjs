import { mkdirSync, writeFileSync } from 'node:fs';

mkdirSync('dist', { recursive: true });
writeFileSync('dist/app.js', 'export const built = true;' + String.fromCharCode(10));
console.log('build output: dist/app.js');
