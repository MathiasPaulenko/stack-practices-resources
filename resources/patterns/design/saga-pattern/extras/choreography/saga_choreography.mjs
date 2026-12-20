import { fileURLToPath } from 'node:url';

// Choreographed saga: order, inventory and payment services reacting through events.
// Run: node saga_choreography.mjs   (no dependencies)

export class EventBus {
  constructor() {
    this.handlers = new Map();
    this.events = [];
  }

  subscribe(eventName, handler) {
    const handlers = this.handlers.get(eventName) ?? [];
    handlers.push(handler);
    this.handlers.set(eventName, handlers);
  }

  async publish(eventName, payload) {
    this.events.push(eventName);
    for (const handler of this.handlers.get(eventName) ?? []) {
      await handler(payload);
    }
  }
}

export class OrderService {
  constructor(bus) {
    this.bus = bus;
    this.orders = new Map();
  }

  async createOrder(order) {
    this.orders.set(order.orderId, { ...order, status: 'pending' });
    await this.bus.publish('OrderCreated', order);
  }

  async completeOrder(orderId) {
    this.orders.get(orderId).status = 'confirmed';
  }

  async cancelOrder(orderId) {
    this.orders.get(orderId).status = 'cancelled';
  }
}

export class InventoryService {
  constructor(bus) {
    this.bus = bus;
    this.reservations = new Map();
  }

  async reserve(orderId, items) {
    this.reservations.set(orderId, items.map((item) => ({ ...item, reserved: true })));
  }

  async release(orderId) {
    this.reservations.delete(orderId);
  }
}

export class PaymentService {
  constructor(bus, { shouldFail = false } = {}) {
    this.bus = bus;
    this.shouldFail = shouldFail;
    this.charges = new Map();
  }

  async charge(orderId, amount) {
    if (this.shouldFail) {
      throw new Error('Payment declined');
    }
    this.charges.set(orderId, { amount, status: 'captured' });
  }
}

export function wireChoreographedSaga(bus, { failPayment = false } = {}) {
  const orderService = new OrderService(bus);
  const inventoryService = new InventoryService(bus);
  const paymentService = new PaymentService(bus, { shouldFail: failPayment });
  const compensations = [];

  bus.subscribe('OrderCreated', async (event) => {
    await inventoryService.reserve(event.orderId, event.items);
    await bus.publish('InventoryReserved', event);
  });

  bus.subscribe('InventoryReserved', async (event) => {
    try {
      await paymentService.charge(event.orderId, event.total);
      await bus.publish('PaymentProcessed', event);
    } catch (error) {
      await bus.publish('PaymentFailed', { ...event, reason: error.message });
    }
  });

  bus.subscribe('PaymentProcessed', async (event) => {
    await orderService.completeOrder(event.orderId);
  });

  bus.subscribe('PaymentFailed', async (event) => {
    await inventoryService.release(event.orderId);
    compensations.push('releaseInventory');
    await orderService.cancelOrder(event.orderId);
    compensations.push('cancelOrder');
  });

  return { orderService, inventoryService, paymentService, compensations };
}

export async function runOrderSaga({ failPayment = false } = {}) {
  const bus = new EventBus();
  const services = wireChoreographedSaga(bus, { failPayment });
  const order = {
    orderId: 'order-1001',
    items: [{ sku: 'sku-42', quantity: 1 }],
    total: 12900,
  };

  await services.orderService.createOrder(order);
  return { ...services, events: bus.events, order: services.orderService.orders.get(order.orderId) };
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const result = await runOrderSaga({ failPayment: true });
  console.log('Events:', result.events.join(' -> '));
  console.log('Compensations:', result.compensations.join(' -> '));
  console.log('Order status:', result.order.status);
}
