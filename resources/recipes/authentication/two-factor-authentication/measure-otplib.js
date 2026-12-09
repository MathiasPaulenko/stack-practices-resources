const { generateSync, verifySync, generateURI } = require('otplib');

const secret = 'GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ';

function fullwidth(ascii) {
  return [...ascii].map((c) => String.fromCharCode(0xff10 + Number(c))).join('');
}

function attempt(fn) {
  try {
    const result = fn();
    if (typeof result === 'boolean') return result;
    if (result && typeof result.valid === 'boolean') return result.valid;
    return result;
  } catch (error) {
    return `rejected_error: ${error.message}`;
  }
}

const rfcToken = generateSync({ secret, epoch: 59, digits: 8 });
const previousToken = generateSync({ secret, epoch: 29, digits: 8 });
const first = verifySync({ secret, token: rfcToken, epoch: 59, digits: 8 });
const second = verifySync({ secret, token: rfcToken, epoch: 59, digits: 8 });
const tolerant = verifySync({
  secret,
  token: previousToken,
  epoch: 59,
  digits: 8,
  epochTolerance: 30,
});
const shaToken = generateSync({ secret, epoch: 59, digits: 8, period: 60, algorithm: 'sha256' });
const shaResult = verifySync({
  secret,
  token: shaToken,
  epoch: 59,
  digits: 8,
  period: 60,
  algorithm: 'sha256',
});

const output = {
  library: 'otplib',
  version: JSON.parse(require('fs').readFileSync(require.resolve('otplib').replace(/dist[\\/].*$/, 'package.json'), 'utf8')).version,
  rfc_vector_sha1_t59: rfcToken,
  rfc_vector_sha1_t59_valid: attempt(() =>
    verifySync({ secret, token: '94287082', epoch: 59, digits: 8 })
  ),
  strict_rejects_previous_step:
    attempt(() => verifySync({ secret, token: previousToken, epoch: 59, digits: 8 })) === false,
  tolerance_accepts_previous_step: tolerant.valid === true && tolerant.delta === -1,
  raw_verifier_accepts_same_code_twice: first.valid === true && second.valid === true,
  fullwidth_digits: attempt(() =>
    verifySync({ secret, token: fullwidth(rfcToken), epoch: 59, digits: 8 })
  ),
  lowercase_secret: attempt(() =>
    verifySync({ secret: secret.toLowerCase(), token: rfcToken, epoch: 59, digits: 8 })
  ),
  excess_base32_padding: attempt(() =>
    verifySync({ secret: `${secret}====`, token: rfcToken, epoch: 59, digits: 8 })
  ),
  sha256_8digit_period60_roundtrip: shaResult.valid,
  sha256_8digit_period60_token: shaToken,
  tolerance_unit: 'seconds',
  replay_key_api: 'timeStep field in VerifyResult',
  sample_uri: generateURI({ issuer: 'ACME & Co', label: 'user+test@example.com', secret }),
};

console.log(JSON.stringify(output, null, 2));
