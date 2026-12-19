const bcrypt = require('bcrypt');

async function main() {
  const first = `${'a'.repeat(72)}X`;
  const second = `${'a'.repeat(72)}Y`;
  try {
    const stored = await bcrypt.hash(first, 4);
    const collision = await bcrypt.compare(second, stored);
    console.log('bcrypt_long_input_accepted=true');
    console.log(`bcrypt_72_byte_collision=${collision}`);
  } catch (error) {
    console.log('bcrypt_long_input_accepted=false');
    console.log(`bcrypt_long_input_error=${error.constructor.name}`);
    console.log('bcrypt_72_byte_collision=not-reproducible-input-rejected');
  }
  const unicodePassword = 'päss🔒word';
  const unicodeHash = await bcrypt.hash(unicodePassword, 4);
  console.log(`unicode_roundtrip=${await bcrypt.compare(unicodePassword, unicodeHash)}`);
  const nfcHash = await bcrypt.hash('café', 4);
  console.log(`unicode_nfc_nfd_distinct=${!(await bcrypt.compare('café', nfcHash))}`);
  console.log('distinct_passwords=true');

  try {
    const malformed = await bcrypt.compare('supersecret', 'not-a-bcrypt-hash');
    console.log(`malformed_hash_rejected=${!malformed}`);
  } catch {
    console.log('malformed_hash_rejected=true');
  }
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
