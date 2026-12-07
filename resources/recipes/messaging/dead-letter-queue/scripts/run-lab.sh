#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
PAYLOAD="$(tr -d '\r\n' < fixtures/poison-order.json)"

cleanup() {
  docker compose down -v >/dev/null 2>&1 || true
}
trap cleanup EXIT

printf '\n[1/8] Starting brokers\n'
docker compose down -v >/dev/null 2>&1 || true
docker compose up -d localstack rabbitmq kafka

printf '\n[2/8] Waiting for services\n'
for service in localstack rabbitmq kafka; do
  for attempt in $(seq 1 40); do
    status="$(docker inspect -f '{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' "dead-letter-queue-${service}-1" 2>/dev/null || true)"
    [ "$status" = "healthy" ] || [ "$status" = "none" ] && break
    sleep 2
  done
done

docker compose exec -T kafka sh -lc '/opt/kafka/bin/kafka-cluster.sh api-versions --bootstrap-server kafka:9092 >/dev/null'

printf '\n[3/8] Running RabbitMQ experiment\n'
python experiments/rabbitmq_dlx_experiment.py

printf '\n[4/8] Running SQS experiment against LocalStack\n'
python experiments/sqs_redrive_experiment.py

printf '\n[5/8] Creating Kafka topics and share-group configuration\n'
docker compose exec -T kafka sh -lc '
set -e
K=/opt/kafka/bin
$K/kafka-topics.sh --bootstrap-server kafka:9092 --create --if-not-exists --topic lab-orders-classic --partitions 1 --replication-factor 1 >/dev/null
$K/kafka-topics.sh --bootstrap-server kafka:9092 --create --if-not-exists --topic lab-orders-classic-dlq --partitions 1 --replication-factor 1 >/dev/null
$K/kafka-topics.sh --bootstrap-server kafka:9092 --create --if-not-exists --topic lab-orders-share --partitions 1 --replication-factor 1 >/dev/null
$K/kafka-topics.sh --bootstrap-server kafka:9092 --create --if-not-exists --topic dlq.lab-orders-share --partitions 1 --replication-factor 1 --config errors.deadletterqueue.group.enable=true >/dev/null
$K/kafka-configs.sh --bootstrap-server kafka:9092 --alter --entity-type groups --entity-name dlq-lab-share --add-config share.auto.offset.reset=earliest,errors.deadletterqueue.topic.name=dlq.lab-orders-share,errors.deadletterqueue.copy.record.enable=true >/dev/null
'

printf '\n[6/8] Publishing the same poison payload to Kafka\n'
docker compose exec -T kafka sh -lc "printf '%s\n' '$PAYLOAD' | /opt/kafka/bin/kafka-console-producer.sh --bootstrap-server kafka:9092 --topic lab-orders-classic >/dev/null && printf '%s\n' '$PAYLOAD' | /opt/kafka/bin/kafka-console-producer.sh --bootstrap-server kafka:9092 --topic lab-orders-share >/dev/null"

printf '\n[7/8] Running Java consumer experiments\n'
docker compose run --rm maven -q -DskipTests package
docker compose run --rm maven -q compile exec:java -Dexec.mainClass=com.stackpractices.dlq.ClassicDltExperiment
docker compose run --rm maven -q compile exec:java -Dexec.mainClass=com.stackpractices.dlq.ShareGroupDlqExperiment

sleep 2

printf '\n[8/8] Capturing outputs and building the evidence matrix\n'
docker compose exec -T kafka sh -lc '/opt/kafka/bin/kafka-console-consumer.sh --bootstrap-server kafka:9092 --topic lab-orders-classic-dlq --from-beginning --max-messages 1 --formatter-property print.headers=true --formatter-property print.partition=true --formatter-property print.offset=true 2>/dev/null' > results/kafka-classic-dlq-output.txt
docker compose exec -T kafka sh -lc '/opt/kafka/bin/kafka-console-consumer.sh --bootstrap-server kafka:9092 --topic dlq.lab-orders-share --from-beginning --max-messages 1 --formatter-property print.headers=true --formatter-property print.partition=true --formatter-property print.offset=true 2>/dev/null' > results/kafka-share-dlq-output.txt
docker compose exec -T kafka sh -lc '/opt/kafka/bin/kafka-features.sh --bootstrap-server kafka:9092 describe | grep share.version' > results/kafka-share-feature.txt
docker compose exec -T kafka sh -lc '/opt/kafka/bin/kafka-configs.sh --bootstrap-server kafka:9092 --describe --entity-type groups --entity-name dlq-lab-share' > results/kafka-share-group-config.txt
python scripts/build-evidence-matrix.py

printf '\nLab complete. Results are in results/.\n'
