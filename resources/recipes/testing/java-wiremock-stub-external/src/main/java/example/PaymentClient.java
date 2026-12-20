package example;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class PaymentClient {
    private static final ObjectMapper OBJECT_MAPPER = new ObjectMapper();

    private final HttpClient httpClient;
    private final String baseUrl;
    private final Duration requestTimeout;

    public PaymentClient(String baseUrl, Duration requestTimeout) {
        this.httpClient = HttpClient.newBuilder()
            .connectTimeout(Duration.ofMillis(300))
            .build();
        this.baseUrl = baseUrl.endsWith("/") ? baseUrl.substring(0, baseUrl.length() - 1) : baseUrl;
        this.requestTimeout = requestTimeout;
    }

    public PaymentResponse createPayment(String orderId, long amountCents) throws IOException, InterruptedException {
        String json = "{\"orderId\":\"" + escapeJson(orderId) + "\",\"amountCents\":" + amountCents + "}";
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(baseUrl + "/payments"))
            .timeout(requestTimeout)
            .header("Content-Type", "application/json")
            .header("Authorization", "Bearer test-token")
            .POST(HttpRequest.BodyPublishers.ofString(json, StandardCharsets.UTF_8))
            .build();

        HttpResponse<String> response = httpClient.send(request, HttpResponse.BodyHandlers.ofString());
        return handle(response);
    }

    public PaymentResponse createPaymentWithRetry(String orderId, long amountCents) throws IOException, InterruptedException {
        try {
            return createPayment(orderId, amountCents);
        } catch (PaymentGatewayException exception) {
            if (exception.status() >= 500 && exception.status() < 600) {
                return createPayment(orderId, amountCents);
            }
            throw exception;
        }
    }

    private PaymentResponse handle(HttpResponse<String> response) throws PaymentGatewayException {
        int status = response.statusCode();
        String body = response.body();
        if (status == 429) {
            throw new RateLimitException("Payment gateway rate limit", status, body, retryAfterSeconds(response));
        }
        if (status >= 500 && status < 600) {
            throw new PaymentGatewayException("Payment gateway failed with status " + status, status, body);
        }
        if (status < 200 || status >= 300) {
            throw new PaymentGatewayException("Unexpected payment gateway status " + status, status, body);
        }
        try {
            JsonNode json = OBJECT_MAPPER.readTree(body);
            String paymentId = requiredText(json, "id", status, body);
            String paymentStatus = requiredText(json, "status", status, body);
            return new PaymentResponse(status, body, paymentId, paymentStatus);
        } catch (JsonProcessingException exception) {
            throw new PaymentGatewayException("Payment gateway returned malformed JSON", status, body, exception);
        }
    }

    private static String requiredText(JsonNode json, String field, int status, String body) throws PaymentGatewayException {
        String value = json.path(field).asText();
        if (value.isBlank()) {
            throw new PaymentGatewayException("Payment gateway response misses " + field, status, body);
        }
        return value;
    }

    private static long retryAfterSeconds(HttpResponse<String> response) {
        return response.headers().firstValue("Retry-After").map(value -> {
            try {
                return Long.parseLong(value);
            } catch (NumberFormatException ignored) {
                return -1L;
            }
        }).orElse(-1L);
    }

    private static String escapeJson(String value) {
        return value.replace("\\", "\\\\").replace("\"", "\\\"");
    }
}
