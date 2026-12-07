// Kafka dead-letter topic with KafkaJS for classic consumer groups.
// Classic consumer groups have no broker-managed DLQ: the client decides when
// the retry budget is exhausted and publishes the record to a separate topic.
// Kafka share groups are a different model; KafkaJS does not implement them here.
//
// Requires: npm install kafkajs

const { Kafka } = require('kafkajs');

const MAX_ATTEMPTS = 3;

async function processOrder(order) {
  if (order.order_id == null) {
    const error = new Error('order_id is required');
    error.permanent = true;
    throw error;
  }
  // Replace this branch with the real handler.
}

async function processWithRetry(order) {
  for (let attempt = 1; attempt <= MAX_ATTEMPTS; attempt += 1) {
    try {
      await processOrder(order);
      return;
    } catch (err) {
      if (err.permanent || attempt === MAX_ATTEMPTS) {
        err.attempts = attempt;
        throw err;
      }
    }
  }
}

async function main() {
  const kafka = new Kafka({ brokers: ['localhost:9092'] });
  const consumer = kafka.consumer({ groupId: 'order-processors' });
  const producer = kafka.producer();

  await consumer.connect();
  await producer.connect();
  await consumer.subscribe({ topic: 'orders', fromBeginning: false });

  await consumer.run({
    eachMessage: async ({ topic, partition, message }) => {
      try {
        await processWithRetry(JSON.parse(message.value.toString()));
      } catch (err) {
        await producer.send({
          topic: 'orders-dlq',
          messages: [{
            key: message.key,
            value: message.value,
            headers: {
              'error.type': err.name,
              'error.message': err.message,
              'original.topic': topic,
              'original.partition': String(partition),
              'original.offset': String(message.offset),
              'retry.count': String(err.attempts || MAX_ATTEMPTS)
            }
          }]
        });
      }
    }
  });
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
