'use strict';

const path = require('node:path');
const express = require('express');
const {
  AuditEventEmitter,
  JsonlAuditSink,
  auditContextMiddleware,
} = require('./audit-express');

const FIXED_TIMESTAMP = '2026-12-17T12:00:00.000Z';
const VALID_AUTHORIZATION = 'Bearer demo-user-42';
const refundedCents = { 42: 0 };

function deterministicIds() {
  let count = 0;
  return () => {
    count += 1;
    return `00000000-0000-4000-8000-${count.toString(16).padStart(12, '0')}`;
  };
}

function buildEmitter() {
  const outDir = path.resolve(process.env.AUDIT_OUT_DIR || '../out/node');
  const sink = new JsonlAuditSink(path.join(outDir, 'audit.jsonl'));
  if (process.env.AUDIT_TEST_MODE === 'true') {
    return new AuditEventEmitter('orders-api', sink, () => FIXED_TIMESTAMP, deterministicIds());
  }
  return new AuditEventEmitter('orders-api', sink);
}

const app = express();
app.use(express.json());
app.use(auditContextMiddleware(buildEmitter()));

function actorFor(req) {
  if (req.get('authorization') === VALID_AUTHORIZATION) {
    return { type: 'user', id: 'demo-user-42' };
  }
  return { type: 'anonymous', id: 'anonymous' };
}

function httpDetails(req, routeTemplate, statusCode) {
  return {
    method: req.method,
    route_template: routeTemplate,
    status_code: statusCode,
  };
}

app.get('/health', (req, res) => {
  res.json({ ok: true });
});

app.post('/orders/:orderId/refund', (req, res) => {
  const emitter = req.auditEmitter;
  const context = req.auditContext;
  const actor = actorFor(req);
  const routeTemplate = '/orders/{order_id}/refund';
  const orderId = req.params.orderId;

  if (actor.type === 'anonymous') {
    emitter.emit(context, {
      action: 'orders.refund',
      resourceType: 'order',
      resourceId: orderId,
      outcome: 'denied',
      actor,
      http: httpDetails(req, routeTemplate, 403),
      metadata: { reason: 'missing_or_invalid_credentials' },
    });
    return res.status(403).json({ detail: 'forbidden' });
  }

  const amountCents = Number.parseInt(req.body.amount_cents || 0, 10);
  const metadata = {
    amount_cents: amountCents,
    reason: req.body.reason || '',
    client_metadata: req.body.metadata || {},
  };

  if (amountCents > 100000) {
    metadata.failure_reason = 'amount_exceeds_order_balance';
    emitter.emit(context, {
      action: 'orders.refund',
      resourceType: 'order',
      resourceId: orderId,
      outcome: 'failure',
      actor,
      http: httpDetails(req, routeTemplate, 422),
      metadata,
    });
    return res.status(422).json({ detail: 'refund rejected' });
  }

  const previousRefundedCents = refundedCents[orderId] || 0;
  refundedCents[orderId] = previousRefundedCents + amountCents;
  emitter.emit(context, {
    action: 'orders.refund',
    resourceType: 'order',
    resourceId: orderId,
    outcome: 'success',
    actor,
    http: httpDetails(req, routeTemplate, 200),
    metadata,
    before: { refunded_cents: previousRefundedCents },
    after: { refunded_cents: refundedCents[orderId] },
    changedFields: ['refunded_cents'],
  });
  return res.json({ order_id: orderId, refunded_cents: amountCents });
});

app.get('/orders/:orderId/export', (req, res) => {
  const emitter = req.auditEmitter;
  const context = req.auditContext;
  const actor = actorFor(req);
  const routeTemplate = '/orders/{order_id}/export';
  const orderId = req.params.orderId;

  if (actor.type === 'anonymous') {
    emitter.emit(context, {
      action: 'orders.export',
      resourceType: 'order',
      resourceId: orderId,
      outcome: 'denied',
      actor,
      http: httpDetails(req, routeTemplate, 403),
      metadata: { reason: 'missing_or_invalid_credentials' },
    });
    return res.status(403).json({ detail: 'forbidden' });
  }

  emitter.emit(context, {
    action: 'orders.export',
    resourceType: 'order',
    resourceId: orderId,
    outcome: 'success',
    actor,
    http: httpDetails(req, routeTemplate, 200),
    metadata: { format: 'csv', row_count: 3 },
  });
  return res.json({ order_id: orderId, export_url: '/exports/order-42.csv' });
});

const port = Number.parseInt(process.env.PORT || '8102', 10);
app.listen(port, '127.0.0.1', () => {
  console.log(`audit demo listening on ${port}`);
});
