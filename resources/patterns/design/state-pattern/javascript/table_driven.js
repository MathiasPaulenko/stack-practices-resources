// Table-driven variant of the order lifecycle.

const TRANSITIONS = new Map([
  ["pending:pay", ["paid", "Processing payment..."]],
  ["pending:cancel", ["cancelled", "Order cancelled"]],
  ["paid:ship", ["shipped", "Shipping order..."]],
  ["paid:cancel", ["cancelled", "Issuing refund..."]],
]);

class InvalidTransition extends Error {
  constructor(message) {
    super(message);
    this.name = "InvalidTransition";
  }
}

class TableOrder {
  constructor(stateName = "pending") {
    this.stateName = stateName;
  }

  fire(event) {
    const transition = TRANSITIONS.get(`${this.stateName}:${event}`);
    if (!transition) {
      throw new InvalidTransition(`${event} not allowed in ${this.stateName}`);
    }
    const [nextState, effect] = transition;
    this.stateName = nextState;
    console.log(effect);
  }

  pay() { this.fire("pay"); }
  ship() { this.fire("ship"); }
  cancel() { this.fire("cancel"); }
}

function runDemo() {
  const order = new TableOrder();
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

module.exports = { InvalidTransition, TableOrder, TRANSITIONS, runDemo };
