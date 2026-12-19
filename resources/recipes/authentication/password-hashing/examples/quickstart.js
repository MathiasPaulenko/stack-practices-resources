const crypto = require('node:crypto');
const { promisify } = require('node:util');
const bcrypt = require('bcrypt');
const argon2 = require('argon2');

const pbkdf2 = promisify(crypto.pbkdf2);
const argon2Options = {
  type: argon2.argon2id,
  memoryCost: 65536,
  timeCost: 3,
  parallelism: 4,
  hashLength: 32,
  saltLength: 16,
};

async function bcryptHash(password) {
  return bcrypt.hash(password, 12);
}

async function bcryptVerify(password, storedHash) {
  try {
    return await bcrypt.compare(password, storedHash);
  } catch {
    return false;
  }
}

async function argon2Hash(password) {
  return argon2.hash(password, argon2Options);
}

async function argon2Verify(password, storedHash) {
  try {
    return await argon2.verify(storedHash, password);
  } catch {
    return false;
  }
}

async function pbkdf2Hash(password, iterations = 600000) {
  const salt = crypto.randomBytes(16);
  const key = await pbkdf2(password, salt, iterations, 32, 'sha256');
  return `pbkdf2_sha256$${iterations}$${salt.toString('hex')}$${key.toString('hex')}`;
}

async function pbkdf2Verify(password, storedHash) {
  try {
    const [scheme, iterations, saltHex, keyHex] = storedHash.split('$');
    if (scheme !== 'pbkdf2_sha256') return false;
    const expected = Buffer.from(keyHex, 'hex');
    const actual = await pbkdf2(password, Buffer.from(saltHex, 'hex'), Number(iterations), expected.length, 'sha256');
    return expected.length === actual.length && crypto.timingSafeEqual(actual, expected);
  } catch {
    return false;
  }
}

async function main() {
  const password = 'supersecret';
  const checks = [
    ['bcrypt', bcryptHash, bcryptVerify],
    ['argon2id', argon2Hash, argon2Verify],
    ['pbkdf2', pbkdf2Hash, pbkdf2Verify],
  ];
  for (const [name, hashFunction, verifyFunction] of checks) {
    const stored = await hashFunction(password);
    console.log(`${name}: correct=${await verifyFunction(password, stored)} wrong=${await verifyFunction('wrong-password', stored)}`);
  }
}

if (require.main === module) {
  main().catch((error) => {
    console.error(error);
    process.exitCode = 1;
  });
}

module.exports = {
  bcryptHash,
  bcryptVerify,
  argon2Hash,
  argon2Verify,
  pbkdf2Hash,
  pbkdf2Verify,
};
