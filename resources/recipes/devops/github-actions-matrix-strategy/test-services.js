import mysql from 'mysql2/promise';
import pg from 'pg';

const databaseType = process.env.DB_TYPE;
const config = {
  host: process.env.DB_HOST ?? '127.0.0.1',
  port: Number(process.env.DB_PORT ?? 0),
  user: process.env.DB_USER,
  password: process.env.DB_PASSWORD,
  database: 'testdb'
};

if (!databaseType || !config.port || !config.user || !config.password) {
  throw new Error('DB_TYPE, DB_PORT, DB_USER and DB_PASSWORD are required');
}

async function testPostgres() {
  const client = new pg.Client({ ...config, connectionTimeoutMillis: 5000 });
  await client.connect();
  try {
    const result = await client.query('select version() as version');
    console.log(`postgres ready: ${result.rows[0].version}`);
  } finally {
    await client.end();
  }
}

async function testMysql() {
  const connection = await mysql.createConnection({ ...config, connectTimeout: 5000 });
  try {
    const [rows] = await connection.query('select version() as version');
    console.log(`mysql ready: ${rows[0].version}`);
  } finally {
    await connection.end();
  }
}

if (databaseType === 'postgres') {
  await testPostgres();
} else if (databaseType === 'mysql') {
  await testMysql();
} else {
  throw new Error(`Unsupported DB_TYPE: ${databaseType}`);
}
