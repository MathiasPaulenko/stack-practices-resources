"""Shared CloudEvents envelope for the multi-broker lab."""
import json

EVENT_TYPE = "com.stackpractices.order.placed.v1"
SOURCE = "//stackpractices/eda-lab/order-service"
FIXED_OCCURRED_AT = "2026-10-01T12:00:00Z"


def build_order_placed(order_id, sequence, customer_id, total_cents):
    return {
        "specversion": "1.0",
        "id": f"{order_id}-{sequence}",
        "source": SOURCE,
        "type": EVENT_TYPE,
        "subject": order_id,
        "time": FIXED_OCCURRED_AT,
        "datacontenttype": "application/json",
        "data": {
            "orderId": order_id,
            "sequence": sequence,
            "customerId": customer_id,
            "totalCents": total_cents,
        },
    }


def build_batch():
    return [
        build_order_placed("order-1001", 1, "customer-17", 4200),
        build_order_placed("order-1003", 1, "customer-23", 1890),
        build_order_placed("order-1001", 2, "customer-17", 4200),
        build_order_placed("order-1003", 2, "customer-23", 1890),
        build_order_placed("order-1001", 3, "customer-17", 4200),
        build_order_placed("order-1003", 3, "customer-23", 1890),
    ]


def validate_order_placed(event):
    required = ["specversion", "id", "source", "type", "subject", "time", "data"]
    missing = [field for field in required if field not in event]
    if missing:
        raise ValueError(f"missing envelope fields: {', '.join(missing)}")
    if event["type"] != EVENT_TYPE:
        raise ValueError(f"unexpected event type: {event['type']}")

    data = event["data"]
    data_required = ["orderId", "sequence", "customerId", "totalCents"]
    data_missing = [field for field in data_required if field not in data]
    if data_missing:
        raise ValueError(f"missing data fields: {', '.join(data_missing)}")
    if data["orderId"] != event["subject"]:
        raise ValueError("data.orderId must match the CloudEvents subject")
    return True


def poison_order_placed():
    event = build_order_placed("order-9000", 1, "customer-99", 500)
    del event["data"]["totalCents"]
    return event


def dumps(event):
    return json.dumps(event, separators=(",", ":"), sort_keys=True)
