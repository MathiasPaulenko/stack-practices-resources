// Managed pg pool backed by short-lived Vault credentials.
// Rotates the pool before the lease expires and revokes the lease on shutdown.
import vault from 'node-vault';
import pg from 'pg';

const { Pool } = pg;
const client = vault({
  apiVersion: 'v1',
  endpoint: process.env.VAULT_ADDR ?? 'http://localhost:8200',
  token: process.env.VAULT_TOKEN,
});

async function getDatabaseCredentials() {
  const result = await client.read('database/creds/app');
  return {
    username: result.data.username,
    password: result.data.password,
    leaseId: result.lease_id,
    leaseDuration: result.lease_duration,
  };
}

class ManagedConnectionPool {
  constructor() {
    this.pool = null;
    this.leaseTimer = null;
    this.leaseId = null;
    this.cached = null;
    this.MAX_CACHE_AGE = 2 * 60 * 60 * 1000;
  }

  async getCredsWithFallback() {
    try {
      const creds = await getDatabaseCredentials();
      this.cached = { ...creds, fetchedAt: Date.now() };
      return this.cached;
    } catch (err) {
      if (this.cached && Date.now() - this.cached.fetchedAt < this.MAX_CACHE_AGE) {
        console.warn('Vault unavailable, using cached credentials', {
          age: Date.now() - this.cached.fetchedAt,
          leaseId: this.cached.leaseId,
        });
        return this.cached;
      }
      throw new Error('Vault unavailable and no valid cached credentials');
    }
  }

  async initialize() {
    const creds = await this.getCredsWithFallback();
    this.leaseId = creds.leaseId; // keep it for renewal and revocation
    this.pool = new Pool({
      host: process.env.PGHOST ?? 'localhost',
      database: process.env.PGDATABASE ?? 'mydb',
      user: creds.username,
      password: creds.password,
      max: 20,
    });
    const renewalMs = (creds.leaseDuration - 60) * 1000;
    this.leaseTimer = setTimeout(() => this.rotate(), renewalMs);
  }

  async rotate() {
    // pool.end() drains in-flight clients before the pool is replaced
    await this.pool?.end();
    await this.initialize();
  }

  query(sql, params) {
    return this.pool.query(sql, params);
  }

  async close() {
    if (this.leaseTimer) clearTimeout(this.leaseTimer);
    await this.pool?.end();
    if (this.leaseId) {
      // node-vault exposes sys/leases/revoke as a generic write
      await client.write('sys/leases/revoke', { lease_id: this.leaseId });
    }
  }
}

const connectionPool = new ManagedConnectionPool();

process.on('SIGTERM', async () => {
  await connectionPool.close();
  process.exit(0);
});

await connectionPool.initialize();
const { rows } = await connectionPool.query('SELECT current_user, now()', []);
console.log('Connected as', rows[0].current_user, 'at', rows[0].now);
await connectionPool.close();
