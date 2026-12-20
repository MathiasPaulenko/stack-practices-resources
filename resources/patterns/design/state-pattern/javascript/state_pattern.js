// Runnable State pattern example for an order lifecycle.

class InvalidTransition extends Error {
  constructor(message) {
    super(message);
    this.name = "InvalidTransition";
  }
}

class OrderState {
  get name() { return "unknown"; }

  pay() { this._reject("pay"); }
  ship() { this._reject("ship"); }
  cancel() { this._reject("cancel"); }

  _reject(event) {
    throw new InvalidTransition(`${event} not allowed in ${this.name}`);
  }
}

class PendingState extends OrderState {
  get name() { return "pending"; }

  pay(order) {
    console.log("Processing payment...");
    order._transitionTo(new PaidState());
  }

  cancel(order) {
    console.log("Order cancelled");
    order._transitionTo(new CancelledState());
  }
}

class PaidState extends OrderState {
  get name() { return "paid"; }

  ship(order) {
    console.log("Shipping order...");
    order._transitionTo(new ShippedState());
  }

  cancel(order) {
    console.log("Issuing refund...");
    order._transitionTo(new CancelledState());
  }
}

class ShippedState extends OrderState {
  get name() { return "shipped"; }
}

class CancelledState extends OrderState {
  get name() { return "cancelled"; }
}

class Order {
  constructor() {
    this._state = new PendingState();
  }

  get stateName() {
    return this._state.name;
  }

  _transitionTo(state) {
    this._state = state;
  }

  pay() { this._state.pay(this); }
  ship() { this._state.ship(this); }
  cancel() { this._state.cancel(this); }
}

function runDemo() {
  const order = new Order();
  order.pay();
  order.ship();
  try {
    order.cancel();
  } catch (error) {
    if (!(error instanceof InvalidTransition)) throw error;
    console.log(`Rejected: ${error.message}`);
  }
}

if (require.main === module) {
  runDemo();
}

module.exports = {
  InvalidTransition,
  OrderState,
  PendingState,
  PaidState,
  ShippedState,
  CancelledState,
  Order,
  runDemo,
};
