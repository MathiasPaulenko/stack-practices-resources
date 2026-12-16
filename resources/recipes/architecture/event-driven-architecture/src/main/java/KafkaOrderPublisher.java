import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerConfig;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.clients.producer.RecordMetadata;
import org.apache.kafka.common.serialization.StringSerializer;

import java.util.List;
import java.util.Properties;
import java.util.concurrent.TimeUnit;

public class KafkaOrderPublisher {
    private static final String TOPIC = "orders.placed";
    private static final String EVENT_TYPE = "com.stackpractices.order.placed.v1";
    private static final String SOURCE = "//stackpractices/eda-lab/order-service";

    record OrderEvent(String orderId, int sequence, String customerId, int totalCents) {
        String cloudEventJson() {
            return "{"
                    + "\"specversion\":\"1.0\","
                    + "\"id\":\"" + orderId + "-" + sequence + "\","
                    + "\"source\":\"" + SOURCE + "\","
                    + "\"type\":\"" + EVENT_TYPE + "\","
                    + "\"subject\":\"" + orderId + "\","
                    + "\"time\":\"2026-10-01T12:00:00Z\","
                    + "\"datacontenttype\":\"application/json\","
                    + "\"data\":{"
                    + "\"orderId\":\"" + orderId + "\","
                    + "\"sequence\":" + sequence + ","
                    + "\"customerId\":\"" + customerId + "\","
                    + "\"totalCents\":" + totalCents
                    + "}}";
        }
    }

    public static void main(String[] args) throws Exception {
        String bootstrapServers = args.length > 0 ? args[0] : "127.0.0.1:9092";
        Properties props = new Properties();
        props.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, bootstrapServers);
        props.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG, StringSerializer.class.getName());
        props.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG, StringSerializer.class.getName());
        props.put(ProducerConfig.ACKS_CONFIG, "all");
        props.put(ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, "true");
        props.put(ProducerConfig.RETRIES_CONFIG, 5);

        List<OrderEvent> batch = List.of(
                new OrderEvent("order-1001", 1, "customer-17", 4200),
                new OrderEvent("order-1003", 1, "customer-23", 1890),
                new OrderEvent("order-1001", 2, "customer-17", 4200),
                new OrderEvent("order-1003", 2, "customer-23", 1890),
                new OrderEvent("order-1001", 3, "customer-17", 4200),
                new OrderEvent("order-1003", 3, "customer-23", 1890)
        );

        try (KafkaProducer<String, String> producer = new KafkaProducer<>(props)) {
            for (OrderEvent event : batch) {
                RecordMetadata metadata = producer.send(new ProducerRecord<>(
                        TOPIC,
                        event.orderId(),
                        event.cloudEventJson()
                )).get(10, TimeUnit.SECONDS);

                System.out.printf(
                        "{\"id\":\"%s-%d\",\"key\":\"%s\",\"partition\":%d,\"offset\":%d}%n",
                        event.orderId(),
                        event.sequence(),
                        event.orderId(),
                        metadata.partition(),
                        metadata.offset()
                );
            }
        }
    }
}
