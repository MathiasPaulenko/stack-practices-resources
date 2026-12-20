const test = require("node:test");
const assert = require("node:assert/strict");
const { InvalidTransition, Order } = require("./state_pattern");

function runQuietly(action) {
  const originalLog = console.log;
  console.log = () => {};
  try {
    action();
  } finally {
    console.log = originalLog;
  }
}

test("happy path: pending -> paid -> shipped", () => {
  const order = new Order();
  runQuietly(() => order.pay());
  assert.equal(order.stateName, "paid");
  runQuietly(() => order.ship());
  assert.equal(order.stateName, "shipped");
});

test("ship before pay is rejected", () => {
  const order = new Order();
  assert.throws(() => order.ship(), /ship not allowed in pending/);
  assert.equal(order.stateName, "pending");
});

test("shipped order cannot be cancelled", () => {
  const order = new Order();
  runQuietly(() => order.pay());
  runQuietly(() => order.ship());
  assert.throws(() => order.cancel(), /cancel not allowed in shipped/);
  assert.equal(order.stateName, "shipped");
});

test("cancelled is terminal", () => {
  const order = new Order();
  runQuietly(() => order.cancel());
  assert.equal(order.stateName, "cancelled");
  for (const event of ["pay", "ship", "cancel"]) {
    assert.throws(() => order[event](), InvalidTransition);
  }
  assert.equal(order.stateName, "cancelled");
});
