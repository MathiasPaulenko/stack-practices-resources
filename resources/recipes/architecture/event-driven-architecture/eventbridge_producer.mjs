#!/usr/bin/env node
// Publish the canonical OrderPlaced event to EventBridge or LocalStack.
import { EventBridgeClient, PutEventsCommand } from "@aws-sdk/client-eventbridge";

const endpoint = process.env.LOCALSTACK_ENDPOINT;
const clientConfig = { region: process.env.AWS_DEFAULT_REGION ?? "us-east-1" };

if (endpoint) {
  clientConfig.endpoint = endpoint;
  clientConfig.credentials = {
    accessKeyId: "test",
    secretAccessKey: "test",
  };
}

const eventBridge = new EventBridgeClient(clientConfig);

export async function publishOrderPlaced(detail, busName = "orders-bus") {
  const response = await eventBridge.send(new PutEventsCommand({
    Entries: [{
      EventBusName: busName,
      Source: "lab.order-service",
      DetailType: "com.stackpractices.order.placed.v1",
      Detail: JSON.stringify(detail),
    }],
  }));

  if (response.FailedEntryCount !== 0) {
    throw new Error(`EventBridge rejected ${response.FailedEntryCount} entries`);
  }
  return response.Entries[0].EventId;
}

if (process.argv[1].endsWith("eventbridge_producer.mjs")) {
  const detail = {
    specversion: "1.0",
    id: "order-1001-1",
    source: "//stackpractices/eda-lab/order-service",
    type: "com.stackpractices.order.placed.v1",
    subject: "order-1001",
    time: "2026-10-01T12:00:00Z",
    datacontenttype: "application/json",
    data: {
      orderId: "order-1001",
      sequence: 1,
      customerId: "customer-17",
      totalCents: 4200,
    },
  };
  const eventId = await publishOrderPlaced(detail);
  console.log(JSON.stringify({ eventId, bus: "orders-bus" }));
}
