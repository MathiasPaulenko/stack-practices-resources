/**
 * Production-shaped TOTP service for Node.js using otplib v13 and node:sqlite.
 *
 * The important part is verify(): otplib returns the matching timeStep, and the
 * conditional UPDATE makes only one concurrent request win that time step.
 */

const crypto = require('node:crypto');
const { DatabaseSync } = require('node:sqlite');
const { generateSecret, generateURI, verifySync } = require('otplib');

const RATE_LIMIT_ATTEMPTS = 5;
const RATE_LIMIT_WINDOW_SECONDS = 300;

class TOTPService {
  constructor(dbPath = ':memory:', issuer = 'StackPractices Demo') {
    this.issuer = issuer;
    const keyHex = process.env.TOTP_ENCRYPTION_KEY;
    this.key = keyHex ? Buffer.from(keyHex, 'hex') : crypto.randomBytes(32);
    if (this.key.length !== 32) throw new Error('TOTP_ENCRYPTION_KEY must be 32 bytes as hex');
    this.db = new DatabaseSync(dbPath);
    this.db.exec(`
      CREATE TABLE IF NOT EXISTS pending_enrollments (
        user_id TEXT PRIMARY KEY,
        encrypted_secret BLOB NOT NULL,
        expires_at INTEGER NOT NULL
      );
      CREATE TABLE IF NOT EXISTS totp_credentials (
        user_id TEXT PRIMARY KEY,
        encrypted_secret BLOB NOT NULL,
        enabled INTEGER NOT NULL,
        last_timecode INTEGER,
        created_at INTEGER NOT NULL
      );
      CREATE TABLE IF NOT EXISTS backup_codes (
        user_id TEXT NOT NULL,
        code_hash TEXT NOT NULL,
        used_at INTEGER,
        PRIMARY KEY (user_id, code_hash)
      );
      CREATE TABLE IF NOT EXISTS verify_attempts (
        key TEXT PRIMARY KEY,
        window_start INTEGER NOT NULL,
        count INTEGER NOT NULL
      );
    `);
  }

  encrypt(plaintext) {
    const iv = crypto.randomBytes(12);
    const cipher = crypto.createCipheriv('aes-256-gcm', this.key, iv);
    return Buffer.concat([iv, cipher.update(plaintext, 'utf8'), cipher.final(), cipher.getAuthTag()]);
  }

  decrypt(payload) {
    const decipher = crypto.createDecipheriv('aes-256-gcm', this.key, payload.subarray(0, 12));
    decipher.setAuthTag(payload.subarray(payload.length - 16));
    return Buffer.concat([
      decipher.update(payload.subarray(12, payload.length - 16)),
      decipher.final(),
    ]).toString('utf8');
  }

  static hashBackupCode(code) {
    const normalized = code.replaceAll('-', '').replaceAll(' ', '').toUpperCase();
    return crypto.createHash('sha256').update(normalized, 'ascii').digest('hex');
  }

  static generateBackupCode() {
    // 16 random bytes = 128 bits. Hex is longer than Base32 but unambiguous.
    const raw = crypto.randomBytes(16).toString('hex').toUpperCase();
    return raw.match(/.{1,4}/g).join('-');
  }

  enroll(userId, email) {
    const secret = generateSecret();
    const uri = generateURI({ issuer: this.issuer, label: email, secret });
    const expiresAt = Math.floor(Date.now() / 1000) + 600;
    this.db.prepare(
      'INSERT OR REPLACE INTO pending_enrollments(user_id, encrypted_secret, expires_at) VALUES (?, ?, ?)'
    ).run(userId, this.encrypt(secret), expiresAt);
    return { provisioningUri: uri, manualEntryKey: secret.match(/.{1,4}/g).join(' '), expiresAt };
  }

  confirm(userId, token, epoch = Math.floor(Date.now() / 1000)) {
    const row = this.db.prepare(
      'SELECT encrypted_secret, expires_at FROM pending_enrollments WHERE user_id = ?'
    ).get(userId);
    if (!row || row.expires_at < epoch) return { enabled: false, reason: 'no_pending_enrollment' };
    const secret = this.decrypt(row.encrypted_secret);
    const result = verifySync({ secret, token, epoch, epochTolerance: 30 });
    if (!result.valid) return { enabled: false, reason: 'invalid_code' };

    const backupCodes = Array.from({ length: 10 }, () => TOTPService.generateBackupCode());
    this.db.exec('BEGIN IMMEDIATE');
    try {
      this.db.prepare(
        'INSERT OR REPLACE INTO totp_credentials(user_id, encrypted_secret, enabled, last_timecode, created_at) VALUES (?, ?, 1, ?, ?)'
      ).run(userId, row.encrypted_secret, result.timeStep, Math.floor(Date.now() / 1000));
      this.db.prepare('DELETE FROM pending_enrollments WHERE user_id = ?').run(userId);
      const insertBackup = this.db.prepare(
        'INSERT INTO backup_codes(user_id, code_hash, used_at) VALUES (?, ?, NULL)'
      );
      for (const code of backupCodes) insertBackup.run(userId, TOTPService.hashBackupCode(code));
      this.db.exec('COMMIT');
    } catch (error) {
      this.db.exec('ROLLBACK');
      throw error;
    }
    return { enabled: true, backupCodes };
  }

  consumeRateLimit(key, now = Math.floor(Date.now() / 1000)) {
    this.db.exec('BEGIN IMMEDIATE');
    try {
      const row = this.db.prepare('SELECT window_start, count FROM verify_attempts WHERE key = ?').get(key);
      if (!row || now - row.window_start >= RATE_LIMIT_WINDOW_SECONDS) {
        this.db.prepare('INSERT OR REPLACE INTO verify_attempts(key, window_start, count) VALUES (?, ?, 1)').run(key, now);
        this.db.exec('COMMIT');
        return true;
      }
      if (row.count >= RATE_LIMIT_ATTEMPTS) {
        this.db.exec('ROLLBACK');
        return false;
      }
      this.db.prepare('UPDATE verify_attempts SET count = count + 1 WHERE key = ?').run(key);
      this.db.exec('COMMIT');
      return true;
    } catch (error) {
      try { this.db.exec('ROLLBACK'); } catch {}
      throw error;
    }
  }

  verify(userId, token, options = {}) {
    const epoch = options.epoch ?? Math.floor(Date.now() / 1000);
    if (!this.consumeRateLimit(options.rateLimitKey ?? userId, epoch)) return { status: 'rate_limited' };

    this.db.exec('BEGIN IMMEDIATE');
    try {
      const credential = this.db.prepare(
        'SELECT encrypted_secret FROM totp_credentials WHERE user_id = ? AND enabled = 1'
      ).get(userId);
      if (!credential) {
        this.db.exec('ROLLBACK');
        return { status: 'not_enabled' };
      }

      const burn = this.db.prepare(
        'UPDATE backup_codes SET used_at = ? WHERE user_id = ? AND code_hash = ? AND used_at IS NULL'
      ).run(Math.floor(Date.now() / 1000), userId, TOTPService.hashBackupCode(token));
      if (burn.changes === 1) {
        this.db.exec('COMMIT');
        return { status: 'accepted', backupCode: true };
      }

      const secret = this.decrypt(credential.encrypted_secret);
      let result;
      try {
        result = verifySync({ secret, token, epoch, epochTolerance: 30 });
      } catch {
        result = { valid: false };
      }
      if (!result.valid) {
        this.db.exec('COMMIT');
        return { status: 'invalid' };
      }

      const update = this.db.prepare(
        'UPDATE totp_credentials SET last_timecode = ? WHERE user_id = ? AND (last_timecode IS NULL OR last_timecode < ?)'
      ).run(result.timeStep, userId, result.timeStep);
      const status = update.changes === 1 ? 'accepted' : 'replay';
      this.db.exec('COMMIT');
      return { status, timeStep: result.timeStep };
    } catch (error) {
      try { this.db.exec('ROLLBACK'); } catch {}
      throw error;
    }
  }
}

module.exports = { TOTPService };
