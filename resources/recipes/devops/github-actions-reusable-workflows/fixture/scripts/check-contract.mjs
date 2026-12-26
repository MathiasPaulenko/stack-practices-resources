const failures = [];

if (!process.env.CONTRACT_TOKEN) {
  failures.push('contract token: missing');
} else {
  console.log('contract token: present');
}

console.log(`input app-name: ${process.env.INPUT_APP_NAME || '(empty)'}`);
console.log(`caller env CONTRACT_MARKER present: ${process.env.CONTRACT_MARKER ? 'yes' : 'no'}`);
console.log(`github repository: ${process.env.GITHUB_REPOSITORY}`);

if (failures.length > 0) {
  for (const failure of failures) console.error(failure);
  process.exit(1);
}
