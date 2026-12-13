const fs = require('fs');
const { Client } = require('pg');
const { QueryTypes, Sequelize } = require('sequelize');
const pgVersion = require('pg/package.json').version;
const sequelizeVersion = require('sequelize/package.json').version;
const {
  findActiveUsers,
  getUsersSorted,
  searchUsersByName,
} = require('./parameterized_queries');

const ATTACK = "x' OR '1'='1";
const APOSTROPHE_EMAIL = "o'connor@example.com";
const LIKE_INPUT = '50%_off';
const MALICIOUS_SORT = 'name; DROP TABLE users--';

const SEED_ROWS = [
  [1, 'Alice Example', 'alice@example.com', true, '2026-01-05T10:00:00Z'],
  [2, "Owen O'Connor", APOSTROPHE_EMAIL, true, '2026-01-04T10:00:00Z'],
  [3, '50%_off Promo', 'promo@example.com', true, '2026-01-03T10:00:00Z'],
  [4, '50xAoff Clone', 'clone@example.com', true, '2026-01-02T10:00:00Z'],
  [5, 'Inactive User', 'inactive@example.com', false, '2026-01-01T10:00:00Z'],
];

function validateSchema(schema) {
  if (!/^[a-z][a-z0-9_]*$/.test(schema)) {
    throw new Error(`Invalid lab schema: ${schema}`);
  }
}

async function resetDatabase(client, schema) {
  validateSchema(schema);
  await client.query(`DROP SCHEMA IF EXISTS ${schema} CASCADE`);
  await client.query(`CREATE SCHEMA ${schema}`);
  await client.query(`SET search_path TO ${schema}`);
  await client.query(`
    CREATE TABLE users (
      id integer PRIMARY KEY,
      name text NOT NULL,
      email text NOT NULL UNIQUE,
      active boolean NOT NULL,
      created_at timestamptz NOT NULL
    )
  `);

  for (const row of SEED_ROWS) {
    await client.query(
      'INSERT INTO users (id, name, email, active, created_at) VALUES ($1, $2, $3, $4, $5)',
      row,
    );
  }
}

async function findUserConcatenated(client, email) {
  const result = await client.query(
    `SELECT id, name, email FROM users WHERE email = '${email}' AND active = true`,
  );
  return result.rows;
}

async function searchUsersUnescaped(client, searchTerm) {
  const result = await client.query(
    'SELECT id, name, email FROM users WHERE name LIKE $1 ORDER BY name',
    [`%${searchTerm}%`],
  );
  return result.rows;
}

async function findUsersSequelizeInterpolated(sequelize, schema, email) {
  validateSchema(schema);
  return sequelize.query(
    `SELECT id, name, email FROM ${schema}.users WHERE email = '${email}' AND active = true`,
    { type: QueryTypes.SELECT },
  );
}

async function findUsersSequelizeBound(sequelize, schema, email) {
  validateSchema(schema);
  return sequelize.query(
    `SELECT id, name, email FROM ${schema}.users WHERE email = $1 AND active = true`,
    { bind: [email], type: QueryTypes.SELECT },
  );
}

function rowsLabel(count) {
  const noun = count === 1 ? 'row' : 'rows';
  return `${count} ${noun} returned`;
}

async function countOrError(fn) {
  try {
    const rows = await fn();
    return [rowsLabel(rows.length), rows];
  } catch (error) {
    return ['SQL syntax error', null];
  }
}

function caseResult(id, input, unprotectedOutcome, protectedOutcome, passed, details) {
  return {
    case: id,
    input,
    unprotected_outcome: unprotectedOutcome,
    protected_outcome: protectedOutcome,
    passed,
    details,
  };
}

async function runCases(client, sequelize, schema) {
  const cases = [];

  const [classicVulnerableOutcome, classicVulnerableRows] = await countOrError(
    () => findUserConcatenated(client, ATTACK),
  );
  const classicSafeRows = await findActiveUsers(client, ATTACK);
  cases.push(caseResult(
    'classic_injection',
    ATTACK,
    classicVulnerableOutcome,
    rowsLabel(classicSafeRows.length),
    (classicVulnerableRows || []).length === 4 && classicSafeRows.length === 0,
    'The concatenated query also returns rows that do not match the email predicate.',
  ));

  const [apostropheVulnerableOutcome, apostropheVulnerableRows] = await countOrError(
    () => findUserConcatenated(client, APOSTROPHE_EMAIL),
  );
  const apostropheSafeRows = await findActiveUsers(client, APOSTROPHE_EMAIL);
  cases.push(caseResult(
    'legitimate_apostrophe',
    APOSTROPHE_EMAIL,
    apostropheVulnerableOutcome,
    rowsLabel(apostropheSafeRows.length),
    apostropheVulnerableRows === null && apostropheSafeRows.length === 1,
    'Binding fixes correctness for a valid email containing an apostrophe.',
  ));

  const validRows = await getUsersSorted(client, 'name', 'asc', 2);
  let rejected = false;
  try {
    await getUsersSorted(client, MALICIOUS_SORT);
  } catch (error) {
    rejected = error.message.startsWith('Invalid sort column:');
  }
  cases.push(caseResult(
    'order_by_allowlist',
    MALICIOUS_SORT,
    'payload becomes ORDER BY text',
    'rejected before execution',
    rejected && validRows.length === 2 && validRows[0].name === '50%_off Promo',
    `Valid sort by name asc starts with '${validRows[0].name}'; the malicious key is rejected.`,
  ));

  let directionRejected = false;
  try {
    await getUsersSorted(client, 'name', 'DESC; DROP TABLE users--');
  } catch (error) {
    directionRejected = error.message.startsWith('Invalid sort direction:');
  }
  cases.push(caseResult(
    'sort_direction_allowlist',
    'DESC; DROP TABLE users--',
    'payload becomes sort direction text',
    'rejected before execution',
    directionRejected,
    'Sort direction accepts only ASC or DESC; anything else is rejected before SQL is built.',
  ));

  const unescapedRows = await searchUsersUnescaped(client, LIKE_INPUT);
  const escapedRows = await searchUsersByName(client, LIKE_INPUT);
  cases.push(caseResult(
    'like_wildcards',
    LIKE_INPUT,
    rowsLabel(unescapedRows.length),
    rowsLabel(escapedRows.length),
    unescapedRows.length === 2 && escapedRows.length === 1,
    'Both queries bind the pattern; only the escaped one treats % and _ as literals.',
  ));

  const ormUnsafeRows = await findUsersSequelizeInterpolated(sequelize, schema, ATTACK);
  const ormSafeRows = await findUsersSequelizeBound(sequelize, schema, ATTACK);
  cases.push(caseResult(
    'orm_raw_escape_hatch',
    ATTACK,
    rowsLabel(ormUnsafeRows.length),
    rowsLabel(ormSafeRows.length),
    ormUnsafeRows.length === 4 && ormSafeRows.length === 0,
    'Interpolating into a Sequelize raw query reopens injection; bind keeps the value as data.',
  ));

  await client.query(
    'INSERT INTO users (id, name, email, active, created_at) VALUES ($1, $2, $3, $4, $5)',
    [100, 'Mallory', ATTACK, true, '2026-01-06T10:00:00Z'],
  );
  const storedResult = await client.query('SELECT email FROM users WHERE id = 100');
  const storedEmail = storedResult.rows[0].email;
  const unsafeRows = await findUserConcatenated(client, storedEmail);
  const safeRows = await findActiveUsers(client, storedEmail);
  cases.push(caseResult(
    'second_order_injection',
    'stored email reused in a later query',
    rowsLabel(unsafeRows.length),
    rowsLabel(safeRows.length),
    unsafeRows.length === 5 && safeRows.length === 1,
    'The insert was parameterized; concatenating the stored value later reopens the hole.',
  ));

  return cases;
}

function writeOutputs(payload) {
  fs.mkdirSync('/results', { recursive: true });
  fs.writeFileSync('/results/node.json', `${JSON.stringify(payload, null, 2)}\n`);

  const lines = [`node harness — ${payload.driver} — ${payload.database_version}`];
  for (const item of payload.cases) {
    const status = item.passed ? 'PASS' : 'FAIL';
    lines.push(`${status} ${item.case}: unprotected=${item.unprotected_outcome}; protected=${item.protected_outcome}`);
  }
  fs.writeFileSync('/results/node.txt', `${lines.join('\n')}\n`);
  console.log(lines.join('\n'));
}

async function main() {
  const client = new Client({ connectionString: process.env.DATABASE_URL });
  const sequelize = new Sequelize(process.env.DATABASE_URL, { logging: false });
  await client.connect();

  try {
    const schema = process.env.LAB_SCHEMA || 'node_lab';
    await resetDatabase(client, schema);
    const versionResult = await client.query('SELECT version()');
    const cases = await runCases(client, sequelize, schema);
    const payload = {
      stack: 'node',
      driver: `pg ${pgVersion}; Sequelize ${sequelizeVersion}`,
      database_version: versionResult.rows[0].version,
      verified_at: new Date().toISOString(),
      cases,
      all_passed: cases.every((item) => item.passed),
    };
    writeOutputs(payload);
    if (!payload.all_passed) {
      process.exitCode = 1;
    }
  } finally {
    await client.end();
    await sequelize.close();
  }
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
