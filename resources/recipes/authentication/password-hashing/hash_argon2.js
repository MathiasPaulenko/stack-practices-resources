const argon2 = require('argon2');

const OPTIONS = {
  type: argon2.argon2id,
  memoryCost: 65536,
  timeCost: 3,
  parallelism: 4,
  hashLength: 32,
  saltLength: 16,
};

async function hashPassword(password) {
  return argon2.hash(password, OPTIONS);
}

async function verifyPassword(password, storedHash) {
  try {
    return await argon2.verify(storedHash, password);
  } catch {
    return false;
  }
}

function needsRehash(storedHash) {
  return argon2.needsRehash(storedHash, OPTIONS);
}

async function main() {
  const stored = await hashPassword('supersecret');
  console.log(`stored format: ${stored.split('$')[3]} hashLength=32 saltLength=16`);
  console.log(`verify correct: ${await verifyPassword('supersecret', stored)}`);
  console.log(`verify wrong: ${await verifyPassword('wrong-password', stored)}`);
  console.log(`needs rehash: ${needsRehash(stored)}`);
}

if (require.main === module) {
  main().catch((error) => {
    console.error(error);
    process.exitCode = 1;
  });
}

module.exports = { hashPassword, verifyPassword, needsRehash };
