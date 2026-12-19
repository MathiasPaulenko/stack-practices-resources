const crypto = require('node:crypto');
const { promisify } = require('node:util');

const pbkdf2 = promisify(crypto.pbkdf2);
const ITERATIONS = 600_000;
const KEY_LENGTH = 32;
const DIGEST = 'sha256';

async function hashPassword(password) {
  const salt = crypto.randomBytes(16);
  const key = await pbkdf2(password, salt, ITERATIONS, KEY_LENGTH, DIGEST);
  return `pbkdf2_sha256$${ITERATIONS}$${salt.toString('hex')}$${key.toString('hex')}`;
}

async function verifyPassword(password, storedHash) {
  try {
    const [scheme, iterations, saltHex, keyHex] = storedHash.split('$');
    if (scheme !== 'pbkdf2_sha256') return false;
    const salt = Buffer.from(saltHex, 'hex');
    const expected = Buffer.from(keyHex, 'hex');
    const derived = await pbkdf2(
      password,
      salt,
      Number.parseInt(iterations, 10),
      expected.length,
      DIGEST,
    );
    return derived.length === expected.length && crypto.timingSafeEqual(derived, expected);
  } catch {
    return false;
  }
}

async function main() {
  const stored = await hashPassword('supersecret');
  console.log(`stored format: pbkdf2_sha256$${ITERATIONS}$<128-bit-salt>$<256-bit-key>`);
  console.log(`verify correct: ${await verifyPassword('supersecret', stored)}`);
  console.log(`verify wrong: ${await verifyPassword('wrong-password', stored)}`);
}

if (require.main === module) {
  main().catch((error) => {
    console.error(error);
    process.exitCode = 1;
  });
}

module.exports = { hashPassword, verifyPassword };
