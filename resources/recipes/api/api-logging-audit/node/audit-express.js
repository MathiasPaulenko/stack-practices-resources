'use strict';

const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');

const SCHEMA_VERSION = 'audit-event/1';
const GENESIS_HASH = '0'.repeat(64);
const CORRELATION_RE = /^[A-Za-z0-9][A-Za-z0-9._:-]{7,127}$/;
const ACTION_RE = /^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+$/;
const JWT_RE = /^eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$/;
const SENSITIVE_KEYS = new Set([
  'password',
  'passwd',
  'secret',
  'token',
  'authorization',
  'api_key',
  'apikey',
  'access_token',
  'refresh_token',
  'id_token',
  'client_secret',
  'private_key',
]);

function canonicalJson(value) {
  if (value === null || typeof value !== 'object') {
    return JSON.stringify(value);
  }
  if (Array.isArray(value)) {
    return `[${value.map((item) => canonicalJson(item)).join(',')}]`;
  }
  return `{${Object.keys(value)
    .sort()
    .map((key) => `${JSON.stringify(key)}:${canonicalJson(value[key])}`)
    .join(',')}}`;
}

function sha256Hex(data) {
  return crypto.createHash('sha256').update(data, 'utf8').digest('hex');
}

function isSensitiveKey(key) {
  const normalized = String(key).toLowerCase().replaceAll('-', '_');
  return (
    SENSITIVE_KEYS.has(normalized) ||
    normalized.endsWith('_password') ||
    normalized.endsWith('_token') ||
    normalized.endsWith('_secret') ||
    normalized.endsWith('_api_key')
  );
}

function redact(value, key = '') {
  if (isSensitiveKey(key)) {
    return '[REDACTED]';
  }
  if (typeof value === 'string' && JWT_RE.test(value)) {
    return '[REDACTED]';
  }
  if (Array.isArray(value)) {
    return value.map((item) => redact(item));
  }
  if (value !== null && typeof value === 'object') {
    return Object.fromEntries(
      Object.entries(value).map(([childKey, childValue]) => [childKey, redact(childValue, childKey)]),
    );
  }
  return value;
}

function normalizeCorrelationId(value) {
  if (value && CORRELATION_RE.test(value)) {
    return value;
  }
  return crypto.randomUUID();
}

function normalizeIp(value) {
  if (!value) {
    return null;
  }
  if (value === '::1' || value === '0:0:0:0:0:0:0:1' || value === '::ffff:127.0.0.1') {
    return '127.0.0.1';
  }
  if (value.startsWith('::ffff:')) {
    return value.slice('::ffff:'.length);
  }
  return value;
}

function requestClientIp(req) {
  const direct = normalizeIp(req.ip || req.socket.remoteAddress);
  if (direct === '127.0.0.1') {
    const forwarded = req.get('x-forwarded-for');
    if (forwarded) {
      return forwarded.split(',')[0].trim();
    }
  }
  return direct;
}

class JsonlAuditSink {
  constructor(filePath) {
    this.path = filePath;
    fs.mkdirSync(path.dirname(filePath), { recursive: true });
    this.sequence = 0;
    this.previousHash = GENESIS_HASH;
    if (fs.existsSync(filePath)) {
      const lines = fs.readFileSync(filePath, 'utf8').split('\n').filter(Boolean);
      if (lines.length > 0) {
        const last = JSON.parse(lines[lines.length - 1]);
        this.sequence = last.sequence;
        this.previousHash = last.entry_hash;
      }
    }
  }

  append(event) {
    this.sequence += 1;
    const chainPart = {
      sequence: this.sequence,
      previous_hash: this.previousHash,
      event,
    };
    const entryHash = sha256Hex(canonicalJson(chainPart));
    const entry = { ...chainPart, entry_hash: entryHash };
    fs.appendFileSync(this.path, `${canonicalJson(entry)}\n`, 'utf8');
    this.previousHash = entryHash;
    return entry;
  }
}

function utcNow() {
  return new Date().toISOString();
}

class AuditEventEmitter {
  constructor(service, sink, clock = utcNow, idGenerator = crypto.randomUUID) {
    this.service = service;
    this.sink = sink;
    this.clock = clock;
    this.idGenerator = idGenerator;
  }

  emit(context, input) {
    const {
      action,
      resourceType,
      resourceId,
      outcome,
      actor = { type: 'anonymous', id: 'anonymous' },
      http = null,
      metadata = {},
      before = null,
      after = null,
      changedFields = null,
    } = input;

    if (!ACTION_RE.test(action)) {
      throw new Error('action must be namespaced, for example orders.refund');
    }
    if (!['success', 'failure', 'denied'].includes(outcome)) {
      throw new Error('outcome must be success, failure or denied');
    }

    const event = {
      schema_version: SCHEMA_VERSION,
      event_id: this.idGenerator(),
      timestamp: this.clock(),
      service: this.service,
      actor,
      action,
      resource: { type: resourceType, id: resourceId },
      outcome,
      correlation_id: context.correlationId,
      client_ip: context.clientIp,
      user_agent: context.userAgent,
      metadata,
    };
    if (http !== null) {
      event.http = http;
    }
    if (before !== null) {
      event.before = before;
    }
    if (after !== null) {
      event.after = after;
    }
    if (changedFields !== null) {
      event.changed_fields = changedFields;
    }
    return this.sink.append(redact(event));
  }
}

function auditContextMiddleware(emitter) {
  return function auditContext(req, res, next) {
    const correlationId = normalizeCorrelationId(req.get('x-correlation-id'));
    req.auditContext = {
      correlationId,
      clientIp: requestClientIp(req),
      userAgent: req.get('user-agent') || null,
    };
    req.auditEmitter = emitter;
    res.setHeader('X-Correlation-Id', correlationId);
    next();
  };
}

module.exports = {
  AuditEventEmitter,
  JsonlAuditSink,
  auditContextMiddleware,
  canonicalJson,
  normalizeCorrelationId,
  redact,
  sha256Hex,
};
