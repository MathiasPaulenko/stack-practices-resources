/**
 * Unit of Work pattern over Node.js built-in SQLite.
 *
 * Registered changes stay in memory until commit() wraps them in a real
 * BEGIN/COMMIT — a failing change triggers ROLLBACK and nothing lands.
 *
 * Run:  node unit-of-work.js   (Node 22.5+; pass --experimental-sqlite on Node 22)
 */
const { DatabaseSync } = require('node:sqlite');

class User {
  constructor(name, email) {
    this.id = null;
    this.name = name;
    this.email = email;
  }
}

const ChangeAction = {
  INSERT: 'INSERT',
  UPDATE: 'UPDATE',
  DELETE: 'DELETE',
};

class UnitOfWork {
  constructor(db) {
    this.db = db;
    this.changes = [];
    // Identity map: one object instance per database row
    this.identityMap = new Map();
    this.committed = false;
  }

  getUser(userId) {
    if (this.identityMap.has(userId)) return this.identityMap.get(userId);
    const row = this.db
      .prepare('SELECT id, name, email FROM users WHERE id = ?')
      .get(userId);
    if (!row) return null;
    const user = new User(row.name, row.email);
    user.id = row.id;
    this.identityMap.set(userId, user);
    return user;
  }

  registerNew(entity) {
    this.changes.push({ entity, action: ChangeAction.INSERT });
  }

  registerDirty(entity) {
    if (!this.changes.some(c => c.entity === entity && c.action === ChangeAction.UPDATE)) {
      this.changes.push({ entity, action: ChangeAction.UPDATE });
    }
  }

  registerDeleted(entity) {
    this.changes.push({ entity, action: ChangeAction.DELETE });
  }

  commit() {
    if (this.committed) throw new Error('Already committed');
    this.db.exec('BEGIN TRANSACTION');
    try {
      for (const change of this.changes) {
        if (change.action === ChangeAction.INSERT) this.insert(change.entity);
        else if (change.action === ChangeAction.UPDATE) this.update(change.entity);
        else if (change.action === ChangeAction.DELETE) this.delete(change.entity);
      }
      this.db.exec('COMMIT');
      this.committed = true;
    } catch (e) {
      this.db.exec('ROLLBACK');
      throw e;
    }
  }

  insert(user) {
    const result = this.db
      .prepare('INSERT INTO users (name, email) VALUES (?, ?)')
      .run(user.name, user.email);
    user.id = Number(result.lastInsertRowid);
    this.identityMap.set(user.id, user);
  }

  update(user) {
    this.db
      .prepare('UPDATE users SET name = ?, email = ? WHERE id = ?')
      .run(user.name, user.email, user.id);
  }

  delete(user) {
    this.db.prepare('DELETE FROM users WHERE id = ?').run(user.id);
    this.identityMap.delete(user.id);
  }
}

// Demo
const db = new DatabaseSync(':memory:');
db.exec('CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL)');

const uow = new UnitOfWork(db);
const alice = new User('Alice', 'alice@example.com');
const bob = new User('Bob', 'bob@example.com');

uow.registerNew(alice);
uow.registerNew(bob);
uow.commit();
console.log(`Committed in one transaction: Alice id=${alice.id}, Bob id=${bob.id}`);

// Identity map: the same row resolves to the same object
const uow2 = new UnitOfWork(db);
const first = uow2.getUser(alice.id);
console.log(`Identity map: getUser(${alice.id}) === getUser(${alice.id}) → ${first === uow2.getUser(alice.id)}`);

// Rollback demo: a failing change leaves nothing behind
const uow3 = new UnitOfWork(db);
uow3.registerNew(new User('Carol', 'carol@example.com'));
uow3.changes.push({ entity: {}, action: ChangeAction.INSERT }); // NULL name violates NOT NULL
try {
  uow3.commit();
} catch (e) {
  const count = db.prepare('SELECT COUNT(*) AS n FROM users').get().n;
  console.log(`Rollback on failure: users table still has ${count} rows`);
}

db.close();
