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

function captureEffect(action) {
  const originalLog = console.log;
  const lines = [];
  console.log = (line) => lines.push(line);
  try {
    action();
  } finally {
    console.log = originalLog;
  }
  return lines.join(" / ");
}

console.log("state,event,result,effect");
for (const [stateName, StateClass] of STATES) {
  for (const event of EVENTS) {
    const order = orderIn(StateClass);
    let result;
    let effect;
    try {
      effect = captureEffect(() => order[event]());
      result = order.stateName;
    } catch (error) {
      if (!(error instanceof InvalidTransition)) throw error;
      result = `error:${error.message}`;
      effect = effect || "";
    }
    console.log(`${stateName},${event},${result},${effect || "-"}`);
  }
}
