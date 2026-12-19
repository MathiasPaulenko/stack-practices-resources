const crypto = require('node:crypto');
const fs = require('node:fs');
const { hashPassword, verifyPassword } = require('./hash_argon2');

const PASSWORD = 'correct horse battery staple';
const legacyMd5 = crypto.createHash('md5').update(PASSWORD, 'utf8').digest('hex');

async function verifyAndMigrate(password, storedHash) {
  if (storedHash.startsWith('md5$')) {
    const candidate = Buffer.from(crypto.createHash('md5').update(password, 'utf8').digest('hex'), 'utf8');
    const expected = Buffer.from(storedHash.slice(4), 'utf8');
    if (candidate.length !== expected.length || !crypto.timingSafeEqual(candidate, expected)) return [false, storedHash];
    return [true, await hashPassword(password)];
  }
  if (await verifyPassword(password, storedHash)) return [true, storedHash];
  return [false, storedHash];
}

function optionValue(name) {
  const index = process.argv.indexOf(`--${name}`);
  return index === -1 ? undefined : process.argv[index + 1];
}

async function main() {
  const output = optionValue('output');
  const stored = `md5$${legacyMd5}`;
  const [valid, migrated] = await verifyAndMigrate(PASSWORD, stored);
  const [wrongValid, wrongStored] = await verifyAndMigrate('wrong-password', stored);
  const dummyHash = await hashPassword('dummy-password-for-missing-user');
  const missingUserDummyVerify = (await verifyPassword('wrong-password', dummyHash)) === false;
  const result = {
    legacy_verified: valid,
    migrated_format: migrated,
    wrong_password_rejected: !wrongValid && wrongStored === stored,
    missing_user_dummy_verify: missingUserDummyVerify,
  };
  fs.writeFileSync(output, `${JSON.stringify(result, null, 2)}\n`, 'utf8');
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
