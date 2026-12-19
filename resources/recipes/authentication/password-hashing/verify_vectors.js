const fs = require('node:fs');
const crypto = require('node:crypto');
const bcrypt = require('bcrypt');
const argon2 = require('argon2');

function loadVectors() {
  const rows = {};
  for (const line of fs.readFileSync('vectors.properties', 'utf8').split(/\r?\n/)) {
    if (!line.trim() || line.startsWith('#')) continue;
    const index = line.indexOf('=');
    rows[line.slice(0, index)] = line.slice(index + 1);
  }
  return rows;
}

async function main() {
  const vectors = loadVectors();
  const c1 = crypto.pbkdf2Sync('password', 'salt', 1, 20, 'sha1').toString('hex');
  const c2 = crypto.pbkdf2Sync('password', 'salt', 2, 20, 'sha1').toString('hex');
  const sha256 = crypto.pbkdf2Sync(
    vectors.password,
    Buffer.from(vectors['pbkdf2.sha256.salt.hex'], 'hex'),
    Number(vectors['pbkdf2.sha256.iterations']),
    32,
    'sha256',
  ).toString('hex');
  const bcryptOk = await bcrypt.compare(vectors.password, vectors['bcrypt.fixture']);
  const argon2Ok = await argon2.verify(vectors['argon2id.fixture'], vectors.password);

  console.log(`pbkdf2_rfc6070_c1=${c1 === vectors['pbkdf2.rfc6070.c1.sha1'] ? 'pass' : 'fail'}`);
  console.log(`pbkdf2_rfc6070_c2=${c2 === vectors['pbkdf2.rfc6070.c2.sha1'] ? 'pass' : 'fail'}`);
  console.log(`pbkdf2_sha256_vector=${sha256 === vectors['pbkdf2.sha256.key.hex'] ? 'pass' : 'fail'}`);
  console.log(`bcrypt_fixture_verify=${bcryptOk ? 'pass' : 'fail'}`);
  console.log(`argon2id_fixture_verify=${argon2Ok ? 'pass' : 'fail'}`);
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
