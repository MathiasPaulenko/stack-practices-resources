import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { parse, stringify } from 'smol-toml';

const source = 'fixtures/valid.toml';
const target = 'results/generated-node.toml';

const config = parse(readFileSync(source, 'utf8'));

console.log(`title=${config.title}`);
console.log(`database=${config.database.host}:${config.database.port}`);
console.log(`servers=${config.servers.length}`);

const generated = {
  title: config.title,
  debug: true,
  database: config.database,
  servers: config.servers,
};
mkdirSync('results', { recursive: true });
writeFileSync(target, stringify(generated));

console.log(`wrote=${target}`);
