const {
  CancelledState,
  InvalidTransition,
  Order,
  PaidState,
  PendingState,
  ShippedState,
} = require("./state_pattern");
const tableDriven = require("./table_driven");

const STATES = [
  ["pending", PendingState],
  ["paid", PaidState],
  ["shipped", ShippedState],
  ["cancelled", CancelledState],
];
const EVENTS = ["pay", "ship", "cancel"];

const implementation = process.argv[2] || "class";
if (!["class", "table"].includes(implementation)) {
  console.error("usage: node transition_matrix.js [class|table]");
  process.exit(2);
}
const ExpectedInvalidTransition = implementation === "table"
  ? tableDriven.InvalidTransition
  : InvalidTransition;

function orderIn(stateName, StateClass) {
  if (implementation === "table") {
    return new tableDriven.TableOrder(stateName);
  }
  const order = new Order();
  order._transitionTo(new StateClass());
  return order;
}

console.log("state,event,result,state_after,effect");
for (const [stateName, StateClass] of STATES) {
  for (const event of EVENTS) {
    const order = orderIn(stateName, StateClass);
    const originalLog = console.log;
    const lines = [];
    let result;
    console.log = (line) => lines.push(line);
    try {
      order[event]();
      result = order.stateName;
    } catch (error) {
      if (!(error instanceof ExpectedInvalidTransition)) throw error;
      result = `error:${error.message}`;
    } finally {
      console.log = originalLog;
    }
    const stateAfter = order.stateName;
    const effect = lines.join(" / ") || "-";
    console.log(`${stateName},${event},${result},${stateAfter},${effect}`);
  }
}
