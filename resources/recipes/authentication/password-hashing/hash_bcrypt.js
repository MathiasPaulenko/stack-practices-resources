const bcrypt = require('bcrypt');

const COST = 12;

async function hashPassword(password) {
  return bcrypt.hash(password, COST);
}

async function verifyPassword(password, storedHash) {
  try {
    return await bcrypt.compare(password, storedHash);
  } catch {
    return false;
  }
}

async function main() {
  const stored = await hashPassword('supersecret');
  console.log(`stored format: ${stored.slice(0, 7)}... cost=${stored.split('$')[2]} salt+hash embedded`);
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
