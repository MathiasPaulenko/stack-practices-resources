const assert = require('node:assert/strict');
const { generateSync } = require('otplib');
const { TOTPService } = require('./totp-service.js');

function enabledService() {
  const service = new TOTPService(':memory:', 'TestApp');
  service.enroll('u1', 'u1@example.com');
  const row = service.db.prepare('SELECT encrypted_secret FROM pending_enrollments WHERE user_id = ?').get('u1');
  const secret = service.decrypt(row.encrypted_secret);
  const epoch = Math.floor(Date.now() / 1000);
  const result = service.confirm('u1', generateSync({ secret, epoch }), epoch);
  assert.equal(result.enabled, true);
  return { service, secret, epoch, backupCodes: result.backupCodes };
}

{
  const { service, secret, epoch } = enabledService();
  const token = generateSync({ secret, epoch: epoch + 30 });
  assert.equal(service.verify('u1', token, { epoch: epoch + 30 }).status, 'accepted');
  assert.equal(service.verify('u1', token, { epoch: epoch + 30 }).status, 'replay');
}

{
  const { service, epoch, backupCodes } = enabledService();
  assert.equal(service.verify('u1', backupCodes[0], { epoch: epoch + 60 }).status, 'accepted');
  assert.equal(service.verify('u1', backupCodes[0], { epoch: epoch + 60 }).status, 'invalid');
}

{
  const { service, epoch } = enabledService();
  const statuses = Array.from({ length: 6 }, () =>
    service.verify('u1', '000000', { epoch: epoch + 60, rateLimitKey: 'same-ip' }).status
  );
  assert.deepEqual(statuses, ['invalid', 'invalid', 'invalid', 'invalid', 'invalid', 'rate_limited']);
}

{
  const { service, epoch } = enabledService();
  assert.equal(service.verify('u1', '１２３４５６', { epoch: epoch + 60 }).status, 'invalid');
}

console.log('4 Node service scenarios passed');
