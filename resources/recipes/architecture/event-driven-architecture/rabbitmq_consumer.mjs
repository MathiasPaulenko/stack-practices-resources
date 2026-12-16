#!/usr/bin/env node
// Consume OrderPlaced events from RabbitMQ with manual acknowledgements.
import amqp from "amqplib";

const url = process.env.RABBITMQ_URL ?? "amqp://localhost";
const once = process.argv.includes("--once");
const processed = new Set();

function validateOrderPlaced(event) {
  for (const field of ["specversion", "id", "source", "type", "subject", "data"]) {
    if (!(field in event)) throw new Error(`missing envelope field: ${field}`);
  }
  for (const field of ["orderId", "sequence", "customerId", "totalCents"]) {
    if (!(field in event.data)) throw new Error(`missing data field: ${field}`);
  }
}

function reserveInventory(event) {
  if (processed.has(event.id)) return "duplicate-skipped";
  processed.add(event.id);
  return "reserved";
}

const connection = await amqp.connect(url);
const channel = await connection.createChannel();

await channel.assertExchange("orders.events", "topic", { durable: true });
await channel.assertExchange("orders.dlx", "fanout", { durable: true });
await channel.assertQueue("inventory.dlq", { durable: true });
await channel.bindQueue("inventory.dlq", "orders.dlx", "");
await channel.assertQueue("inventory.q", {
  durable: true,
  arguments: {
    "x-dead-letter-exchange": "orders.dlx",
    "x-dead-letter-routing-key": "inventory.poison",
  },
});
await channel.bindQueue("inventory.q", "orders.events", "order.placed");
await channel.prefetch(1);

async function shutdown() {
  await channel.close();
  await connection.close();
}

await channel.consume("inventory.q", async (message) => {
  if (!message) return;
  const event = JSON.parse(message.content.toString());

  try {
    validateOrderPlaced(event);
    const outcome = reserveInventory(event);
    console.log(JSON.stringify({
      id: event.id,
      subject: event.subject,
      sequence: event.data.sequence,
      redelivered: message.fields.redelivered,
      outcome,
    }));
    channel.ack(message);
  } catch (error) {
    console.log(JSON.stringify({
      id: event.id ?? "unknown",
      redelivered: message.fields.redelivered,
      outcome: "dead-lettered",
      reason: error.message,
    }));
    channel.nack(message, false, false);
  }

  if (once) await shutdown();
}, { noAck: false });
