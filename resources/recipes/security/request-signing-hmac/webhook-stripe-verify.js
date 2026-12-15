// Stripe-style webhook verification — the signature header carries the
// timestamp inside it ("t=...,v1=...") and may hold several v1 values
// while the provider rotates secrets.
import crypto from 'node:crypto';
import { pathToFileURL } from 'node:url';

export function verifyWebhook(rawBody, signatureHeader, secret) {
    const parts = signatureHeader.split(',');
    const timestamp = parts.find(p => p.startsWith('t='))?.split('=')[1];
    const signatures = parts
        .filter(p => p.startsWith('v1='))
        .map(p => p.split('=')[1]);

    if (!timestamp || !/^\d+$/.test(timestamp) || signatures.length === 0) return false;

    // Reject stale timestamps (5 minute window)
    const age = Math.floor(Date.now() / 1000) - Number(timestamp);
    if (age > 300 || age < -300) return false;

    // Stripe signs: timestamp + "." + raw body
    const expected = crypto
        .createHmac('sha256', secret)
        .update(`${timestamp}.${rawBody}`, 'utf8')
        .digest('hex');

    // timingSafeEqual throws on length mismatch — validate hex before comparing
    const expectedBytes = Buffer.from(expected, 'hex');
    return signatures.some(sig => {
        if (!/^[0-9a-fA-F]{64}$/.test(sig)) return false;
        return crypto.timingSafeEqual(Buffer.from(sig, 'hex'), expectedBytes);
    });
}

// Demo: sign a payload in Stripe's format, then verify it
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
    const secret = 'whsec_test_secret';
    const body = '{"type":"payment_intent.succeeded"}';
    const t = Math.floor(Date.now() / 1000);
    const sig = crypto
        .createHmac('sha256', secret)
        .update(`${t}.${body}`, 'utf8')
        .digest('hex');
    const header = `t=${t},v1=${sig}`;
    console.log('header:', header);
    console.log('verify:', verifyWebhook(body, header, secret));          // true
    console.log('wrong-secret:', verifyWebhook(body, header, 'wrong-secret')); // false
    console.log('invalid-ts:', verifyWebhook(body, `t=abc,v1=${sig}`, secret)); // false
    console.log('bad-hex:', verifyWebhook(body, `t=${t},v1=zz`, secret)); // false
}
