package com.stackpractices.dlq;

import java.time.Duration;
import java.util.Collections;
import java.util.Properties;
import org.apache.kafka.clients.consumer.AcknowledgeType;
import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.KafkaShareConsumer;
import org.apache.kafka.clients.consumer.ShareConsumer;
import org.apache.kafka.common.serialization.StringDeserializer;

public final class ShareGroupDlqExperiment {
    private static final String SOURCE = "lab-orders-share";
    private static final String GROUP = "dlq-lab-share";

    private ShareGroupDlqExperiment() {
    }

    public static void main(String[] args) {
        Properties props = new Properties();
        props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "kafka:9092");
        props.put(ConsumerConfig.GROUP_ID_CONFIG, GROUP);
        props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG, StringDeserializer.class.getName());
        props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG, StringDeserializer.class.getName());
        props.put("share.acknowledgement.mode", "explicit");

        try (ShareConsumer<String, String> consumer = new KafkaShareConsumer<>(props)) {
            consumer.subscribe(Collections.singletonList(SOURCE));
            long deadline = System.currentTimeMillis() + 20000;
            while (System.currentTimeMillis() < deadline) {
                ConsumerRecords<String, String> records = consumer.poll(Duration.ofMillis(500));
                for (ConsumerRecord<String, String> record : records) {
                    if (isPoison(record.value())) {
                        consumer.acknowledge(record, AcknowledgeType.REJECT);
                        consumer.commitSync();
                        System.out.println("SHARE_REJECT topic=" + record.topic() + " partition=" + record.partition() + " offset=" + record.offset());
                        return;
                    }
                    consumer.acknowledge(record, AcknowledgeType.ACCEPT);
                }
                consumer.commitSync();
            }
            throw new IllegalStateException("no source record arrived in " + SOURCE);
        } catch (Exception e) {
            throw new RuntimeException(e);
        }
    }

    private static boolean isPoison(String payload) {
        return payload.contains("\"order_id\": null") || payload.contains("\"order_id\":null");
    }
}
