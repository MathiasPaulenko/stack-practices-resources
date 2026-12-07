package com.stackpractices.dlq;

import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Collections;
import java.util.Properties;
import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerConfig;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.common.header.internals.RecordHeader;
import org.apache.kafka.common.serialization.StringDeserializer;
import org.apache.kafka.common.serialization.StringSerializer;

public final class ClassicDltExperiment {
    private static final String SOURCE = "lab-orders-classic";
    private static final String DLT = "lab-orders-classic-dlq";
    private static final String GROUP = "dlq-lab-classic";

    private ClassicDltExperiment() {
    }

    public static void main(String[] args) {
        Properties consumerProps = new Properties();
        consumerProps.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "kafka:9092");
        consumerProps.put(ConsumerConfig.GROUP_ID_CONFIG, GROUP);
        consumerProps.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG, StringDeserializer.class.getName());
        consumerProps.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG, StringDeserializer.class.getName());
        consumerProps.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, "false");
        consumerProps.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");

        Properties producerProps = new Properties();
        producerProps.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, "kafka:9092");
        producerProps.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG, StringSerializer.class.getName());
        producerProps.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG, StringSerializer.class.getName());
        producerProps.put(ProducerConfig.ACKS_CONFIG, "all");

        try (KafkaConsumer<String, String> consumer = new KafkaConsumer<>(consumerProps);
             KafkaProducer<String, String> producer = new KafkaProducer<>(producerProps)) {
            consumer.subscribe(Collections.singletonList(SOURCE));
            long deadline = System.currentTimeMillis() + 20000;
            while (System.currentTimeMillis() < deadline) {
                ConsumerRecords<String, String> records = consumer.poll(Duration.ofMillis(500));
                for (ConsumerRecord<String, String> record : records) {
                    String error = validate(record.value());
                    if (error == null) {
                        consumer.commitSync();
                        continue;
                    }
                    ProducerRecord<String, String> dlt = new ProducerRecord<>(DLT, record.key(), record.value());
                    header(dlt, "error.type", "schema_validation");
                    header(dlt, "error.message", error);
                    header(dlt, "original.topic", record.topic());
                    header(dlt, "original.partition", String.valueOf(record.partition()));
                    header(dlt, "original.offset", String.valueOf(record.offset()));
                    header(dlt, "retry.count", "3");
                    producer.send(dlt).get();
                    consumer.commitSync();
                    System.out.println("CLASSIC_DLT topic=" + record.topic() + " partition=" + record.partition() + " offset=" + record.offset() + " error=" + error);
                    return;
                }
            }
            throw new IllegalStateException("no source record arrived in " + SOURCE);
        } catch (Exception e) {
            throw new RuntimeException(e);
        }
    }

    private static void header(ProducerRecord<String, String> record, String key, String value) {
        record.headers().add(new RecordHeader(key, value.getBytes(StandardCharsets.UTF_8)));
    }

    private static String validate(String payload) {
        if (payload.contains("\"order_id\": null") || payload.contains("\"order_id\":null")) {
            return "order_id is required";
        }
        return null;
    }
}
