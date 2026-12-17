package com.stackpractices.audit;

import jakarta.servlet.http.HttpServletRequest;
import java.io.IOException;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class DemoController {
    private static final String VALID_AUTHORIZATION = "Bearer demo-user-42";
    private static final ConcurrentMap<String, Integer> REFUNDED_CENTS = new ConcurrentHashMap<>();

    @GetMapping("/health")
    public Map<String, Object> health() {
        return Map.of("ok", true);
    }

    @PostMapping("/orders/{orderId}/refund")
    public ResponseEntity<Map<String, Object>> refundOrder(
            @PathVariable String orderId,
            @RequestBody Map<String, Object> payload,
            HttpServletRequest request) throws IOException {
        AuditCore.AuditEventEmitter emitter = emitter(request);
        AuditCore.AuditContext context = context(request);
        Map<String, Object> actor = actorFor(request);
        Map<String, Object> http = httpDetails(request, "/orders/{order_id}/refund", 403);

        if ("anonymous".equals(actor.get("type"))) {
            emitter.emit(context, new AuditCore.AuditInput(
                    "orders.refund",
                    "order",
                    orderId,
                    "denied",
                    actor,
                    http,
                    Map.of("reason", "missing_or_invalid_credentials"),
                    null,
                    null,
                    null));
            return ResponseEntity.status(HttpStatus.FORBIDDEN).body(Map.of("detail", "forbidden"));
        }

        int amountCents = amountCents(payload.get("amount_cents"));
        Map<String, Object> metadata = new LinkedHashMap<>();
        metadata.put("amount_cents", amountCents);
        metadata.put("reason", payload.getOrDefault("reason", ""));
        metadata.put("client_metadata", payload.getOrDefault("metadata", Map.of()));

        if (amountCents > 100_000) {
            metadata.put("failure_reason", "amount_exceeds_order_balance");
            emitter.emit(context, new AuditCore.AuditInput(
                    "orders.refund",
                    "order",
                    orderId,
                    "failure",
                    actor,
                    httpDetails(request, "/orders/{order_id}/refund", 422),
                    metadata,
                    null,
                    null,
                    null));
            return ResponseEntity.unprocessableEntity().body(Map.of("detail", "refund rejected"));
        }

        int previousRefundedCents = REFUNDED_CENTS.getOrDefault(orderId, 0);
        REFUNDED_CENTS.put(orderId, previousRefundedCents + amountCents);
        emitter.emit(context, new AuditCore.AuditInput(
                "orders.refund",
                "order",
                orderId,
                "success",
                actor,
                httpDetails(request, "/orders/{order_id}/refund", 200),
                metadata,
                Map.of("refunded_cents", previousRefundedCents),
                Map.of("refunded_cents", REFUNDED_CENTS.get(orderId)),
                List.of("refunded_cents")));
        return ResponseEntity.ok(Map.of(
                "order_id", orderId,
                "refunded_cents", amountCents));
    }

    @GetMapping("/orders/{orderId}/export")
    public ResponseEntity<Map<String, Object>> exportOrder(
            @PathVariable String orderId,
            HttpServletRequest request) throws IOException {
        AuditCore.AuditEventEmitter emitter = emitter(request);
        AuditCore.AuditContext context = context(request);
        Map<String, Object> actor = actorFor(request);

        if ("anonymous".equals(actor.get("type"))) {
            emitter.emit(context, new AuditCore.AuditInput(
                    "orders.export",
                    "order",
                    orderId,
                    "denied",
                    actor,
                    httpDetails(request, "/orders/{order_id}/export", 403),
                    Map.of("reason", "missing_or_invalid_credentials"),
                    null,
                    null,
                    null));
            return ResponseEntity.status(HttpStatus.FORBIDDEN).body(Map.of("detail", "forbidden"));
        }

        emitter.emit(context, new AuditCore.AuditInput(
                "orders.export",
                "order",
                orderId,
                "success",
                actor,
                httpDetails(request, "/orders/{order_id}/export", 200),
                Map.of("format", "csv", "row_count", 3),
                null,
                null,
                null));
        return ResponseEntity.ok(Map.of(
                "order_id", orderId,
                "export_url", "/exports/order-42.csv"));
    }

    private static AuditCore.AuditEventEmitter emitter(HttpServletRequest request) {
        return (AuditCore.AuditEventEmitter) request.getAttribute(AuditCore.EMITTER_ATTRIBUTE);
    }

    private static AuditCore.AuditContext context(HttpServletRequest request) {
        return (AuditCore.AuditContext) request.getAttribute(AuditCore.CONTEXT_ATTRIBUTE);
    }

    private static Map<String, Object> actorFor(HttpServletRequest request) {
        if (VALID_AUTHORIZATION.equals(request.getHeader("authorization"))) {
            return Map.of("type", "user", "id", "demo-user-42");
        }
        return Map.of("type", "anonymous", "id", "anonymous");
    }

    private static Map<String, Object> httpDetails(
            HttpServletRequest request,
            String routeTemplate,
            int statusCode) {
        return Map.of(
                "method", request.getMethod(),
                "route_template", routeTemplate,
                "status_code", statusCode);
    }

    private static int amountCents(Object raw) {
        if (raw instanceof Number number) {
            return number.intValue();
        }
        return Integer.parseInt(String.valueOf(raw));
    }
}
