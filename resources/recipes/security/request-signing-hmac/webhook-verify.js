// Webhook signature verification with nonce-based replay protection.
// Run the dependency-free demo with `node webhook-verify.js`.
// Run the Express server with `npm install express redis` and `node webhook-verify.js --serve`.
import crypto from 'node:crypto';
import { pathToFileURL } from 'node:url';

const REPLAY_WINDOW = 5 * 60;

function signMessage(secret, timestamp, nonce, body) {
  return crypto
    .createHmac('sha256', secret)
    .update(`${timestamp}.${nonce}.${body.toString('utf8')}`)
    .digest('base64');
}

export async function verifyWebhook(secret, req, replayStore) {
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

  const expected = signMessage(secret, timestamp, nonce, body);
  const received = Buffer.from(typeof signature === 'string' ? signature : '', 'utf8');
  const expectedBytes = Buffer.from(expected, 'utf8');
  if (received.length !== expectedBytes.length || !crypto.timingSafeEqual(received, expectedBytes)) {
    throw new Error('Invalid signature');
  }

  const created = await replayStore.setNx(`webhook:nonce:${nonce}`, REPLAY_WINDOW);
  if (!created) {
    throw new Error('Nonce already used — possible replay attack');
  }
  return true;
}

async function serve() {
  const [{ default: express }, redis] = await Promise.all([
    import('express'),
    import('redis'),
  ]);
  const app = express();
  const redisClient = redis.createClient({ url: process.env.REDIS_URL });
  await redisClient.connect();

  const replayStore = {
    setNx: (key, ttlSeconds) => redisClient.set(key, '1', {
      NX: true,
      EX: ttlSeconds,
    }),
  };

  app.post('/webhook',
    express.raw({ type: 'application/json' }),
    async (req, res) => {
      try {
        await verifyWebhook(process.env.WEBHOOK_SECRET, req, replayStore);
        res.status(200).json({ ok: true });
      } catch (err) {
        res.status(401).json({ error: err.message });
      }
    },
  );

  app.listen(3000, () => console.log('webhook listener on :3000'));
}

async function demo() {
  const seen = new Set();
  const replayStore = {
    async setNx(key) {
      if (seen.has(key)) return null;
      seen.add(key);
      return 'OK';
    },
  };
  const secret = 'whsec_demo_secret';
  const timestamp = Math.floor(Date.now() / 1000).toString();
  const nonce = 'demo-nonce-1';
  const body = Buffer.from('{"type":"demo.event"}');
  const signature = signMessage(secret, timestamp, nonce, body);
  const request = {
    headers: {
      'x-webhook-signature': signature,
      'x-webhook-timestamp': timestamp,
      'x-webhook-nonce': nonce,
    },
    body,
  };
  const attempt = async (mutate = value => value) => {
    try {
      const copy = { headers: { ...request.headers }, body: Buffer.from(request.body) };
      return await verifyWebhook(secret, mutate(copy), replayStore);
    } catch {
      return false;
    }
  };

  console.log('verify:', await attempt());
  console.log('replay:', await attempt());
  console.log('bad-signature:', await attempt(req => {
    req.headers['x-webhook-signature'] = 'bad';
    return req;
  }));
  console.log('invalid-ts:', await attempt(req => {
    req.headers['x-webhook-timestamp'] = 'not-a-number';
    return req;
  }));
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const main = process.argv.includes('--serve') ? serve : demo;
  main().catch(err => {
    console.error(err);
    process.exitCode = 1;
  });
}
