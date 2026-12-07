| System | DLQ shape | Measured trigger | Metadata in DLQ | Payload | Replay |
|---|---|---|---|---|---|
| SQS standard | broker-native redrive | ApproximateReceiveCount exceeded maxReceiveCount=3 | message attributes survive; receive count observed as 4 in the DLQ under LocalStack | copied | native redrive in AWS; manual in the lab |
| RabbitMQ quorum | broker-native DLX by policy | delivery count reached policy delivery-limit=3; fourth delivery carried x-delivery-count=3 | x-death, x-first-death-queue, x-first-death-reason | copied | manual republish |
| Kafka consumer group | client-managed DLT | application validation failure after retry budget | custom error.type/error.message/original.* headers | copied only if the client copies it | manual republish; consumer offsets decide whether replay is seen |
| Kafka share group | broker-side DLQ (share.version=2) | explicit AcknowledgeType.REJECT; delivery-count exhaustion also applies | __dlq.errors.topic/partition/offset/group/delivery.count/message | copied because errors.deadletterqueue.copy.record.enable=true | manual republish |
