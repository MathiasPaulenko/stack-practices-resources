import crypto from 'node:crypto';

const UNRESERVED = new Set('ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~');

export function uriEncode(text) {
  const out = [];
  for (const byte of Buffer.from(text, 'utf8')) {
    const char = String.fromCharCode(byte);
    out.push(UNRESERVED.has(char) ? char : `%${byte.toString(16).toUpperCase().padStart(2, '0')}`);
  }
  return out.join('');
}

export function uriDecode(text) {
  const bytes = [];
  for (let i = 0; i < text.length; i += 1) {
    if (text[i] === '%') {
      if (i + 2 >= text.length) throw new Error('truncated percent escape');
      const hex = text.slice(i + 1, i + 3);
      if (!/^[0-9A-Fa-f]{2}$/.test(hex)) throw new Error('invalid percent escape');
      bytes.push(parseInt(hex, 16));
      i += 2;
    } else {
      bytes.push(...Buffer.from(text[i], 'utf8'));
    }
  }
  return new TextDecoder('utf-8', { fatal: true }).decode(Uint8Array.from(bytes));
}

function compareEncodedAscii(a, b) {
  if (a < b) return -1;
  if (a > b) return 1;
  return 0;
}

export function canonicalQuery(query) {
  if (!query) return '';
  return query.split('&')
    .map((part) => {
      const index = part.indexOf('=');
      const key = index === -1 ? part : part.slice(0, index);
      const value = index === -1 ? '' : part.slice(index + 1);
      return [uriEncode(uriDecode(key)), uriEncode(uriDecode(value))];
    })
    .sort(([keyA, valueA], [keyB, valueB]) => keyA === keyB ? compareEncodedAscii(valueA, valueB) : compareEncodedAscii(keyA, keyB))
    .map(([key, value]) => `${key}=${value}`)
    .join('&');
}

export function canonicalString(method, path, query, timestamp, body) {
  const bodySha256 = crypto.createHash('sha256').update(body).digest('hex');
  return [method.toUpperCase(), path, canonicalQuery(query), timestamp, bodySha256].join('\n');
}

export function sign(secret, method, path, query, timestamp, body) {
  return crypto.createHmac('sha256', secret)
    .update(canonicalString(method, path, query, timestamp, body), 'utf8')
    .digest('hex');
}

function parseTimestamp(timestamp) {
  const match = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})Z$/.exec(timestamp);
  if (!match) return null;
  const [year, month, day, hour, minute, second] = match.slice(1).map(Number);
  const parsed = new Date(0);
  parsed.setUTCFullYear(year, month - 1, day);
  parsed.setUTCHours(hour, minute, second, 0);
  const roundTrips = parsed.getUTCFullYear() === year
    && parsed.getUTCMonth() === month - 1
    && parsed.getUTCDate() === day
    && parsed.getUTCHours() === hour
    && parsed.getUTCMinutes() === minute
    && parsed.getUTCSeconds() === second;
  return roundTrips ? parsed : null;
}

export function verify(secret, method, path, query, timestamp, body, signature, now = new Date(), maxAgeSeconds = 300) {
  const sentAt = parseTimestamp(timestamp);
  if (!sentAt) return false;
  if (Math.abs((now.getTime() - sentAt.getTime()) / 1000) > maxAgeSeconds) return false;
  if (typeof signature !== 'string') return false;
  let expected;
  try {
    expected = sign(secret, method, path, query, timestamp, body);
  } catch {
    return false;
  }
  const expectedBytes = Buffer.from(expected, 'utf8');
  const signatureBytes = Buffer.from(signature.toLowerCase(), 'utf8');
  return expectedBytes.length === signatureBytes.length && crypto.timingSafeEqual(expectedBytes, signatureBytes);
}

export function headersFor(secret, method, path, query, body, timestamp = new Date().toISOString().replace(/\.\d{3}Z$/, 'Z')) {
  return {
    'X-Request-Timestamp': timestamp,
    'X-Request-Signature': sign(secret, method, path, query, timestamp, body),
  };
}
