package com.stackpractices.audit;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.function.Supplier;
import java.util.regex.Pattern;
import org.springframework.web.filter.OncePerRequestFilter;

/** Audit-event primitives shared by the Spring filter and business code. */
public final class AuditCore {
    public static final String SCHEMA_VERSION = "audit-event/1";
    public static final String GENESIS_HASH = "0".repeat(64);
    public static final String CONTEXT_ATTRIBUTE = "auditContext";
    public static final String EMITTER_ATTRIBUTE = "auditEmitter";

    private static final ObjectMapper MAPPER = new ObjectMapper()
            .configure(SerializationFeature.ORDER_MAP_ENTRIES_BY_KEYS, true);
    private static final Pattern CORRELATION_RE = Pattern.compile("^[A-Za-z0-9][A-Za-z0-9._:-]{7,127}$");
    private static final Pattern ACTION_RE = Pattern.compile("^[a-z][a-z0-9_]*(\\.[a-z][a-z0-9_]*)+$");
    private static final Pattern JWT_RE = Pattern.compile("^eyJ[A-Za-z0-9_-]+\\.[A-Za-z0-9_-]+\\.[A-Za-z0-9_-]+$");
    private static final List<String> SENSITIVE_KEYS = List.of(
            "password", "passwd", "secret", "token", "authorization", "api_key", "apikey",
            "access_token", "refresh_token", "id_token", "client_secret", "private_key");

    private AuditCore() {
    }

    public static String canonicalJson(Object value) {
        try {
            return MAPPER.writeValueAsString(value);
        } catch (IOException error) {
            throw new IllegalStateException("audit event is not serializable", error);
        }
    }

    public static String sha256Hex(String value) {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            byte[] bytes = digest.digest(value.getBytes(StandardCharsets.UTF_8));
            StringBuilder hex = new StringBuilder(bytes.length * 2);
            for (byte current : bytes) {
                hex.append(String.format("%02x", current));
            }
            return hex.toString();
        } catch (NoSuchAlgorithmException error) {
            throw new IllegalStateException(error);
        }
    }

    public static boolean isSensitiveKey(String key) {
        String normalized = key.toLowerCase().replace('-', '_');
        return SENSITIVE_KEYS.contains(normalized)
                || normalized.endsWith("_password")
                || normalized.endsWith("_token")
                || normalized.endsWith("_secret")
                || normalized.endsWith("_api_key");
    }

    public static Object redact(Object value) {
        return redact(value, "");
    }

    private static Object redact(Object value, String key) {
        if (isSensitiveKey(key)) {
            return "[REDACTED]";
        }
        if (value instanceof String text && JWT_RE.matcher(text).matches()) {
            return "[REDACTED]";
        }
        if (value instanceof Map<?, ?> object) {
            Map<String, Object> copy = new LinkedHashMap<>();
            for (Map.Entry<?, ?> entry : object.entrySet()) {
                String childKey = String.valueOf(entry.getKey());
                copy.put(childKey, redact(entry.getValue(), childKey));
            }
            return copy;
        }
        if (value instanceof List<?> list) {
            List<Object> copy = new ArrayList<>();
            for (Object item : list) {
                copy.add(redact(item));
            }
            return copy;
        }
        return value;
    }

    public static String normalizeCorrelationId(String value) {
        if (value != null && CORRELATION_RE.matcher(value).matches()) {
            return value;
        }
        return UUID.randomUUID().toString();
    }

    public static String normalizeIp(String value) {
        if (value == null || value.isBlank()) {
            return null;
        }
        if (value.equals("::1") || value.equals("0:0:0:0:0:0:0:1") || value.equals("::ffff:127.0.0.1")) {
            return "127.0.0.1";
        }
        if (value.startsWith("::ffff:")) {
            return value.substring("::ffff:".length());
        }
        return value;
    }

    public static String requestClientIp(HttpServletRequest request) {
        String direct = normalizeIp(request.getRemoteAddr());
        if ("127.0.0.1".equals(direct)) {
            String forwarded = request.getHeader("x-forwarded-for");
            if (forwarded != null && !forwarded.isBlank()) {
                return forwarded.split(",", 2)[0].trim();
            }
        }
        return direct;
    }

    public record AuditContext(String correlationId, String clientIp, String userAgent) {
    }

    public record AuditInput(
            String action,
            String resourceType,
            String resourceId,
            String outcome,
            Map<String, Object> actor,
            Map<String, Object> http,
            Map<String, Object> metadata,
            Map<String, Object> before,
            Map<String, Object> after,
            List<String> changedFields) {
    }

    /** Append-only JSONL sink with a SHA-256 hash chain per entry. */
    public static final class JsonlAuditSink {
        private final Path path;
        private int sequence;
        private String previousHash = GENESIS_HASH;

        public JsonlAuditSink(Path path) throws IOException {
            this.path = path;
            Files.createDirectories(path.getParent());
            if (Files.exists(path)) {
                List<String> lines = Files.readAllLines(path, StandardCharsets.UTF_8);
                for (int index = lines.size() - 1; index >= 0; index--) {
                    String line = lines.get(index).trim();
                    if (!line.isEmpty()) {
                        Map<String, Object> last = MAPPER.readValue(line, new TypeReference<>() {
                        });
                        this.sequence = ((Number) last.get("sequence")).intValue();
                        this.previousHash = String.valueOf(last.get("entry_hash"));
                        break;
                    }
                }
            }
        }

        public synchronized Map<String, Object> append(Map<String, Object> event) throws IOException {
            sequence += 1;
            Map<String, Object> chainPart = new LinkedHashMap<>();
            chainPart.put("sequence", sequence);
            chainPart.put("previous_hash", previousHash);
            chainPart.put("event", event);
            String entryHash = sha256Hex(canonicalJson(chainPart));
            Map<String, Object> entry = new LinkedHashMap<>(chainPart);
            entry.put("entry_hash", entryHash);
            Files.writeString(
                    path,
                    canonicalJson(entry) + "\n",
                    StandardCharsets.UTF_8,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.APPEND);
            previousHash = entryHash;
            return entry;
        }
    }

    /** Builds schema-shaped events and appends them through the configured sink. */
    public static final class AuditEventEmitter {
        private final String service;
        private final JsonlAuditSink sink;
        private final Supplier<String> clock;
        private final Supplier<String> idGenerator;

        public AuditEventEmitter(String service, JsonlAuditSink sink) {
            this(
                    service,
                    sink,
                    () -> Instant.now().truncatedTo(ChronoUnit.MILLIS).toString(),
                    () -> UUID.randomUUID().toString());
        }

        public AuditEventEmitter(
                String service,
                JsonlAuditSink sink,
                Supplier<String> clock,
                Supplier<String> idGenerator) {
            this.service = service;
            this.sink = sink;
            this.clock = clock;
            this.idGenerator = idGenerator;
        }

        public Map<String, Object> emit(AuditContext context, AuditInput input) throws IOException {
            if (!ACTION_RE.matcher(input.action()).matches()) {
                throw new IllegalArgumentException("action must be namespaced, for example orders.refund");
            }
            if (!List.of("success", "failure", "denied").contains(input.outcome())) {
                throw new IllegalArgumentException("outcome must be success, failure or denied");
            }

            Map<String, Object> event = new HashMap<>();
            event.put("schema_version", SCHEMA_VERSION);
            event.put("event_id", idGenerator.get());
            event.put("timestamp", clock.get());
            event.put("service", service);
            event.put("actor", input.actor() == null
                    ? Map.of("type", "anonymous", "id", "anonymous")
                    : input.actor());
            event.put("action", input.action());
            event.put("resource", Map.of("type", input.resourceType(), "id", input.resourceId()));
            event.put("outcome", input.outcome());
            event.put("correlation_id", context.correlationId());
            event.put("client_ip", context.clientIp());
            event.put("user_agent", context.userAgent());
            event.put("metadata", input.metadata() == null ? Map.of() : input.metadata());
            if (input.http() != null) {
                event.put("http", input.http());
            }
            if (input.before() != null) {
                event.put("before", input.before());
            }
            if (input.after() != null) {
                event.put("after", input.after());
            }
            if (input.changedFields() != null) {
                event.put("changed_fields", input.changedFields());
            }
            @SuppressWarnings("unchecked")
            Map<String, Object> redacted = (Map<String, Object>) redact(event);
            return sink.append(redacted);
        }
    }

    /** Creates request context once; business code decides which events are audited. */
    public static final class AuditFilter extends OncePerRequestFilter {
        private final AuditEventEmitter emitter;

        public AuditFilter(AuditEventEmitter emitter) {
            this.emitter = emitter;
        }

        @Override
        protected void doFilterInternal(
                HttpServletRequest request,
                HttpServletResponse response,
                FilterChain filterChain) throws ServletException, IOException {
            String correlationId = normalizeCorrelationId(request.getHeader("x-correlation-id"));
            AuditContext context = new AuditContext(
                    correlationId,
                    requestClientIp(request),
                    request.getHeader("user-agent"));
            request.setAttribute(CONTEXT_ATTRIBUTE, context);
            request.setAttribute(EMITTER_ATTRIBUTE, emitter);
            response.setHeader("X-Correlation-Id", correlationId);
            filterChain.doFilter(request, response);
        }
    }
}
