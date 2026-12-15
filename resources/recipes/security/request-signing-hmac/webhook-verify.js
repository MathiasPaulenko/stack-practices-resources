// Webhook signature verification with nonce-based replay protection.
// Requires: npm install express redis
import crypto from 'node:crypto';
import express from 'express';
import redis from 'redis';

const REPLAY_WINDOW = 5 * 60;
const app = express();
const redisClient = redis.createClient({ url: process.env.REDIS_URL });

async function verifyWebhook(secret, req) {
  const signature = req.headers['x-webhook-signature'];
  const timestamp = req.headers['x-webhook-timestamp'];
  const nonce = req.headers['x-webhook-nonce'];
  const body = req.body;

  if (!timestamp || !nonce) {
    throw new Error('Missing timestamp or nonce');
  }

  const timestampSeconds = Number(timestamp);
  const now = Math.floor(Date.now() / 1000);
  if (!Number.isFinite(timestampSeconds) || Math.abs(now - timestampSeconds) > REPLAY_WINDOW) {
    throw new Error('Timestamp outside replay window');
  }

  const message = `${timestamp}.${nonce}.${body.toString('utf8')}`;
  const expected = crypto
    .createHmac('sha256', secret)
    .update(message)
    .digest('base64');

  const received = Buffer.from(signature || '');
  const expectedBytes = Buffer.from(expected);
  if (received.length !== expectedBytes.length || !crypto.timingSafeEqual(received, expectedBytes)) {
    throw new Error('Invalid signature');
  }

  // Consume the nonce only after authentication. An invalid signature must
  // not burn the retry state for a legitimate signed request.
  const nonceKey = `webhook:nonce:${nonce}`;
  const created = await redisClient.set(nonceKey, '1', {
    NX: true,
    EX: REPLAY_WINDOW,
  });
  if (!created) {
    throw new Error('Nonce already used — possible replay attack');
  }
}

app.post('/webhook',
  express.raw({ type: 'application/json' }),
  async (req, res) => {
    try {
      await verifyWebhook(process.env.WEBHOOK_SECRET, req);
      res.status(200).json({ ok: true });
    } catch (err) {
      res.status(401).json({ error: err.message });
    }
  },
);

async function main() {
  await redisClient.connect();
  app.listen(3000, () => console.log('webhook listener on :3000'));
}

main();
