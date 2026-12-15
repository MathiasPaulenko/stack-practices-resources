package com.stackpractices.notifications;

import tools.jackson.databind.json.JsonMapper;
import java.io.IOException;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.socket.CloseStatus;
import org.springframework.web.socket.TextMessage;
import org.springframework.web.socket.WebSocketSession;
import org.springframework.web.socket.config.annotation.EnableWebSocket;
import org.springframework.web.socket.config.annotation.WebSocketConfigurer;
import org.springframework.web.socket.config.annotation.WebSocketHandlerRegistry;
import org.springframework.web.socket.handler.TextWebSocketHandler;
import redis.clients.jedis.JedisPubSub;
import redis.clients.jedis.RedisClient;
import redis.clients.jedis.StreamEntryID;
import redis.clients.jedis.params.XAddParams;
import redis.clients.jedis.resps.StreamEntry;

@SpringBootApplication
@EnableWebSocket
@RestController
public class NotificationServer implements WebSocketConfigurer {
    private static final String CHANNEL = "notifications";
    private static final JsonMapper MAPPER = JsonMapper.builder().build();

    private final String instance = env("INSTANCE", "java-" + ProcessHandle.current().pid());
    private final boolean replay = !"false".equals(env("REPLAY", "true"));
    private final int retainedMessages = Integer.parseInt(env("RETAINED_MESSAGES", "20"));
    private final RedisClient redis = RedisClient.create(env("REDIS_URL", "redis://127.0.0.1:6379"));
    private final RedisClient subscriber = RedisClient.create(env("REDIS_URL", "redis://127.0.0.1:6379"));
    private final NotificationContract.LocalDelivery<WebSocketSession> delivery = new NotificationContract.LocalDelivery<>();
    private final JedisPubSub listener = new JedisPubSub() {
        @Override
        public void onMessage(String channel, String encoded) {
            if (!CHANNEL.equals(channel)) return;
            try {
                Map<String, Object> message = MAPPER.readValue(encoded, Map.class);
                String target = (String) message.get("target");
                delivery.deliver(target, encoded, (socket, payload) -> {
                    synchronized (socket) {
                        if (!socket.isOpen()) throw new IOException("socket closed");
                        socket.sendMessage(new TextMessage(payload));
                    }
                });
            } catch (Exception ignored) {
                // Malformed pub/sub frames must not kill the instance.
            }
        }
    };
    private volatile boolean running = true;
    private Thread subscriberThread;

    public static void main(String[] args) {
        SpringApplication.run(NotificationServer.class, args);
    }

    private static String env(String name, String fallback) {
        String value = System.getenv(name);
        return value == null || value.isEmpty() ? fallback : value;
    }

    private static boolean validTarget(String target) {
        return target != null && target.matches("^(room|user|ephemeral):[A-Za-z0-9_.-]{1,80}$");
    }

    private static String streamKey(String target) {
        return "notifications:" + target;
    }

    private static Map<String, String> queryParams(String rawQuery) {
        Map<String, String> values = new HashMap<>();
        if (rawQuery == null) return values;
        for (String pair : rawQuery.split("&")) {
            String[] parts = pair.split("=", 2);
            if (parts.length == 2) {
                values.put(
                    URLDecoder.decode(parts[0], StandardCharsets.UTF_8),
                    URLDecoder.decode(parts[1], StandardCharsets.UTF_8)
                );
            }
        }
        return values;
    }

    @Override
    public void registerWebSocketHandlers(WebSocketHandlerRegistry registry) {
        registry.addHandler(new NotificationSocketHandler(), "/ws");
        startSubscriber();
    }

    private void startSubscriber() {
        if (subscriberThread != null) return;
        subscriberThread = new Thread(() -> {
            while (running) {
                try {
                    subscriber.subscribe(listener, CHANNEL);
                } catch (Exception ignored) {
                    if (!running) return;
                    try {
                        Thread.sleep(250);
                    } catch (InterruptedException interrupted) {
                        Thread.currentThread().interrupt();
                        return;
                    }
                }
            }
        }, instance + "-redis-subscriber");
        subscriberThread.setDaemon(true);
        subscriberThread.start();
    }

    @GetMapping("/health")
    public ResponseEntity<Map<String, Object>> health() {
        try {
            redis.ping();
            return ResponseEntity.ok(Map.of("ok", true, "instance", instance, "replay", replay));
        } catch (Exception error) {
            return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE).body(
                Map.of("ok", false, "instance", instance, "replay", replay, "error", "redis unavailable")
            );
        }
    }

    @PostMapping("/notify")
    public ResponseEntity<?> notify(@RequestBody Map<String, Object> input) throws Exception {
        String target = String.valueOf(input.getOrDefault("target", ""));
        String text = String.valueOf(input.getOrDefault("text", ""));
        String kind = String.valueOf(input.getOrDefault("type", "info"));
        if (text.length() > 1000) text = text.substring(0, 1000);
        if (!validTarget(target) || text.isEmpty()) {
            return ResponseEntity.badRequest().body(Map.of("error", "target and non-empty text are required"));
        }

        boolean durable = replay && !target.startsWith("ephemeral:");
        Map<String, Object> message = new HashMap<>();
        message.put("type", "notification");
        message.put("id", durable ? null : "live-" + instance + "-" + UUID.randomUUID());
        message.put("target", target);
        message.put("kind", kind.length() > 40 ? kind.substring(0, 40) : kind);
        message.put("text", text);
        message.put("ts", System.currentTimeMillis());
        message.put("instance", instance);

        if (durable) {
            Map<String, String> fields = Map.of(
                "target", target,
                "kind", String.valueOf(message.get("kind")),
                "text", text,
                "ts", String.valueOf(message.get("ts")),
                "instance", instance
            );
            StreamEntryID id = redis.xadd(
                streamKey(target),
                fields,
                XAddParams.xAddParams().maxLen(retainedMessages)
            );
            message.put("id", id.toString());
        }

        String encoded = MAPPER.writeValueAsString(message);
        redis.publish(CHANNEL, encoded);
        return ResponseEntity.status(HttpStatus.ACCEPTED).body(message);
    }

    private List<Map<String, Object>> readStreamEntries(String target) throws IOException {
        List<StreamEntry> rows = redis.xrange(streamKey(target), "-", "+");
        List<Map<String, Object>> entries = new ArrayList<>();
        for (StreamEntry row : rows) {
            Map<String, String> fields = row.getFields();
            Map<String, Object> entry = new HashMap<>();
            entry.put("type", "notification");
            entry.put("id", row.getID().toString());
            entry.put("target", fields.get("target"));
            entry.put("kind", fields.get("kind"));
            entry.put("text", fields.get("text"));
            entry.put("ts", Long.parseLong(fields.get("ts")));
            entry.put("instance", fields.get("instance"));
            entries.add(entry);
        }
        return entries;
    }

    private void sendReplay(WebSocketSession session, String target, String lastSeen) throws IOException {
        List<Map<String, Object>> entries = readStreamEntries(target);
        NotificationContract.ReplayPlan plan = NotificationContract.replayPlan(entries, lastSeen);
        if ("gap".equals(plan.status)) {
            Map<String, String> gap = Map.of("type", "gap", "reason", plan.reason, "target", target);
            session.sendMessage(new TextMessage(MAPPER.writeValueAsString(gap)));
            return;
        }
        for (Map<String, Object> entry : plan.entries) {
            session.sendMessage(new TextMessage(MAPPER.writeValueAsString(entry)));
        }
    }

    private final class NotificationSocketHandler extends TextWebSocketHandler {
        @Override
        public void afterConnectionEstablished(WebSocketSession session) throws Exception {
            Map<String, String> query = queryParams(session.getUri() == null ? null : session.getUri().getRawQuery());
            String target = query.getOrDefault("target", "room:orders");
            String user = query.getOrDefault("user", "anonymous");
            String lastSeen = query.get("lastSeen");

            if (!validTarget(target) || (target.startsWith("user:") && !target.equals("user:" + user))) {
                session.close(new CloseStatus(4403, "target not allowed for this user"));
                return;
            }

            delivery.join(target, session);
            session.sendMessage(new TextMessage(MAPPER.writeValueAsString(
                Map.of("type", "connected", "instance", instance, "target", target)
            )));

            if (replay && lastSeen != null && !target.startsWith("ephemeral:")) {
                try {
                    sendReplay(session, target, lastSeen);
                } catch (Exception error) {
                    session.close(new CloseStatus(1011, "replay failed"));
                }
            }
        }

        @Override
        public void afterConnectionClosed(WebSocketSession session, CloseStatus status) {
            removeEverywhere(session);
        }

        @Override
        public void handleTransportError(WebSocketSession session, Throwable exception) {
            removeEverywhere(session);
        }

        private void removeEverywhere(WebSocketSession session) {
            Map<String, String> query = queryParams(session.getUri() == null ? null : session.getUri().getRawQuery());
            delivery.leave(query.getOrDefault("target", "room:orders"), session);
        }
    }
}
