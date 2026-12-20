const {
  CancelledState,
  InvalidTransition,
  Order,
  PaidState,
  PendingState,
  ShippedState,
} = require("./state_pattern");

const STATES = [
  ["pending", PendingState],
  ["paid", PaidState],
  ["shipped", ShippedState],
  ["cancelled", CancelledState],
];
const EVENTS = ["pay", "ship", "cancel"];

function orderIn(StateClass) {
  const order = new Order();
  order._transitionTo(new StateClass());
  return order;
}

console.log("state,event,result,state_after,effect");
for (const [stateName, StateClass] of STATES) {
  for (const event of EVENTS) {
    const order = orderIn(StateClass);
    const originalLog = console.log;
    const lines = [];
    let result;
    console.log = (line) => lines.push(line);
    try {
      order[event]();
      result = order.stateName;
    } catch (error) {
      if (!(error instanceof InvalidTransition)) throw error;
      result = `error:${error.message}`;
    } finally {
      console.log = originalLog;
    }
    const stateAfter = order.stateName;
    const effect = lines.join(" / ") || "-";
    console.log(`${stateName},${event},${result},${stateAfter},${effect}`);
  }
}
