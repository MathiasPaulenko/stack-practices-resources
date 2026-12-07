"""Run the SQS redrive experiment against LocalStack."""
import json
import time
from pathlib import Path

import boto3
from botocore.exceptions import ClientError

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "sqs-result.json"
ENDPOINT = "http://localhost:4566"
PAYLOAD = (ROOT / "fixtures" / "poison-order.json").read_text(encoding="utf-8").strip()


def delete_if_exists(sqs, name: str) -> None:
    try:
        url = sqs.get_queue_url(QueueName=name)["QueueUrl"]
        sqs.delete_queue(QueueUrl=url)
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") not in {"AWS.SimpleQueueService.NonExistentQueue", "QueueDoesNotExist"}:
            raise


def main() -> None:
    sqs = boto3.client(
        "sqs",
        endpoint_url=ENDPOINT,
        region_name="us-east-1",
        aws_access_key_id="test",
        aws_secret_access_key="test",
    )
    for name in ("lab-orders", "lab-orders-dlq"):
        delete_if_exists(sqs, name)

    dlq_url = sqs.create_queue(QueueName="lab-orders-dlq")["QueueUrl"]
    main_url = sqs.create_queue(QueueName="lab-orders")["QueueUrl"]
    dlq_arn = sqs.get_queue_attributes(QueueUrl=dlq_url, AttributeNames=["QueueArn"])["Attributes"]["QueueArn"]
    sqs.set_queue_attributes(
        QueueUrl=main_url,
        Attributes={
            "VisibilityTimeout": "2",
            "RedrivePolicy": json.dumps({"deadLetterTargetArn": dlq_arn, "maxReceiveCount": 3}),
        },
    )
    sqs.send_message(
        QueueUrl=main_url,
        MessageBody=PAYLOAD,
        MessageAttributes={
            "lab_message_id": {"StringValue": "lab-poison-sqs-001", "DataType": "String"},
            "error_expected": {"StringValue": "schema_validation", "DataType": "String"},
        },
    )

    receives = []
    deadline = time.time() + 25
    while time.time() < deadline:
        response = sqs.receive_message(
            QueueUrl=main_url,
            MaxNumberOfMessages=1,
            VisibilityTimeout=2,
            WaitTimeSeconds=0,
            AttributeNames=["ApproximateReceiveCount"],
            MessageAttributeNames=["All"],
        )
        for msg in response.get("Messages", []):
            count = int(msg["Attributes"]["ApproximateReceiveCount"])
            if count <= 3:
                receives.append({
                    "receive_count": count,
                    "action": "not deleted; visibility timeout expires",
                })
            # Do not delete: this models a consumer that fails after receiving the message.

        dlq_messages = sqs.receive_message(
            QueueUrl=dlq_url,
            MaxNumberOfMessages=1,
            WaitTimeSeconds=0,
            AttributeNames=["ApproximateReceiveCount"],
            MessageAttributeNames=["All"],
        ).get("Messages", [])
        if dlq_messages:
            msg = dlq_messages[0]
            result = {
                "broker": "Amazon SQS",
                "mode": "standard queue + redrive policy (LocalStack)",
                "input_file": "fixtures/poison-order.json",
                "trigger": "ApproximateReceiveCount exceeded maxReceiveCount=3",
                "max_receive_count": 3,
                "receives_observed": receives,
                "dlq_message": {
                    "message_id": msg["MessageId"],
                    "approximate_receive_count": msg["Attributes"].get("ApproximateReceiveCount"),
                    "message_attributes": msg.get("MessageAttributes", {}),
                    "payload": msg["Body"],
                },
                "broker_moves_message": True,
                "payload_copied": True,
                "ordering_note": "standard queues do not promise strict ordering; FIFO dead-lettering breaks per-group sequencing",
                "localstack_caveat": "mechanics executed against LocalStack; retention semantics are documented from AWS rather than re-measured locally",
            }
            OUT.write_text(json.dumps(result, indent=2), encoding="utf-8")
            print(json.dumps({"status": "ok", "receives": len(receives), "dlq_receive_count": result["dlq_message"]["approximate_receive_count"]}))
            return
        time.sleep(1.1)

    raise RuntimeError(f"message did not reach DLQ; receives={receives}")


if __name__ == "__main__":
    main()
