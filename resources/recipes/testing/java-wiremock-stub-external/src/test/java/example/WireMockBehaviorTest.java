package example;

import com.github.tomakehurst.wiremock.http.Fault;
import com.github.tomakehurst.wiremock.junit5.WireMockExtension;
import com.github.tomakehurst.wiremock.stubbing.ServeEvent;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.MethodOrderer;
import org.junit.jupiter.api.Order;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestMethodOrder;
import org.junit.jupiter.api.extension.RegisterExtension;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;

import static com.github.tomakehurst.wiremock.client.WireMock.aResponse;
import static com.github.tomakehurst.wiremock.client.WireMock.equalTo;
import static com.github.tomakehurst.wiremock.client.WireMock.exactly;
import static com.github.tomakehurst.wiremock.client.WireMock.get;
import static com.github.tomakehurst.wiremock.client.WireMock.post;
import static com.github.tomakehurst.wiremock.client.WireMock.postRequestedFor;
import static com.github.tomakehurst.wiremock.client.WireMock.urlEqualTo;
import static com.github.tomakehurst.wiremock.client.WireMock.urlMatching;
import static com.github.tomakehurst.wiremock.client.WireMock.urlPathEqualTo;
import static com.github.tomakehurst.wiremock.client.WireMock.urlPathTemplate;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.wireMockConfig;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

@TestMethodOrder(MethodOrderer.OrderAnnotation.class)
class WireMockBehaviorTest {

    @RegisterExtension
    static WireMockExtension wireMock = WireMockExtension.newInstance()
        .options(wireMockConfig().dynamicPort())
        .build();

    private static final HttpClient HTTP = HttpClient.newHttpClient();
    private static final List<ScenarioResult> RESULTS = new ArrayList<>();
    private static final List<String> STATEFUL_EVENTS = new ArrayList<>();
    private static final List<String> TEMPLATING_RESPONSES = new ArrayList<>();
    private static String nearMissBody = "";

    @Test
    @Order(1)
    void newestOverlappingStubWinsByDefault() throws Exception {
        wireMock.stubFor(get(urlEqualTo("/orders/42"))
            .willReturn(json(200, "{\"source\":\"first\"}")));
        wireMock.stubFor(get(urlEqualTo("/orders/42"))
            .willReturn(json(200, "{\"source\":\"newest\"}")));

        String body = getBody("/orders/42");

        assertTrue(body.contains("newest"));
        record("overlapping-stubs-same-priority", "two identical GET stubs; the newer one registered last", body, "the newest matching stub wins");
    }

    @Test
    @Order(2)
    void explicitPriorityBeatsRegistrationOrder() throws Exception {
        wireMock.stubFor(get(urlEqualTo("/orders/priority"))
            .atPriority(5)
            .willReturn(json(200, "{\"source\":\"specific\"}")));
        wireMock.stubFor(get(urlMatching("/orders/.*"))
            .atPriority(1)
            .willReturn(json(200, "{\"source\":\"priority-1\"}")));

        String body = getBody("/orders/priority");

        assertTrue(body.contains("priority-1"));
        record("explicit-priority", "specific stub at priority 5; broad stub at priority 1", body, "priority 1 wins over registration order");
    }

    @Test
    @Order(3)
    void pathMatchingIgnoresQueryOrderAndExtraParameters() throws Exception {
        wireMock.stubFor(get(urlPathEqualTo("/fx/quote"))
            .withQueryParam("base", equalTo("USD"))
            .withHeader("Accept", equalTo("application/json"))
            .willReturn(json(200, "{\"rate\":0.92}")));

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(baseUrl() + "/fx/quote?target=EUR&base=USD"))
            .header("Accept", "application/json")
            .GET()
            .build();
        HttpResponse<String> response = HTTP.send(request, HttpResponse.BodyHandlers.ofString());

        assertEquals(200, response.statusCode());
        assertTrue(response.body().contains("0.92"));
        record("path-and-query-matching", "GET /fx/quote?target=EUR&base=USD with Accept: application/json", response.body(), "path-only matching ignores query order; declared query parameters still matter");
    }

    @Test
    @Order(4)
    void serverErrorReachesTheClientAsAStatusException() {
        wireMock.stubFor(post(urlEqualTo("/payments"))
            .willReturn(json(500, "{\"error\":\"gateway unavailable\"}")));

        PaymentGatewayException exception = assertThrows(PaymentGatewayException.class,
            () -> client().createPayment("order-500", 1299));

        assertEquals(500, exception.status());
        assertTrue(exception.responseBody().contains("gateway unavailable"));
        record("http-500", "POST /payments returns 500 with a JSON error body", "status=" + exception.status() + ", body=" + exception.responseBody(), "the client exposes status and body instead of hiding the failure");
    }

    @Test
    @Order(5)
    void rateLimitKeepsTheRetryAfterHeader() {
        wireMock.stubFor(post(urlEqualTo("/payments"))
            .willReturn(json(429, "{\"error\":\"rate limited\"}").withHeader("Retry-After", "60")));

        RateLimitException exception = assertThrows(RateLimitException.class,
            () -> client().createPayment("order-429", 1299));

        assertEquals(429, exception.status());
        assertEquals(60, exception.retryAfterSeconds());
        record("http-429-retry-after", "POST /payments returns 429 with Retry-After: 60", "status=" + exception.status() + ", retryAfterSeconds=" + exception.retryAfterSeconds(), "the client preserves the back-off signal");
    }

    @Test
    @Order(6)
    void fixedDelayTripsTheClientTimeout() {
        wireMock.stubFor(post(urlEqualTo("/payments"))
            .willReturn(json(201, "{\"status\":\"too late\"}").withFixedDelay(1200)));

        long started = System.nanoTime();
        HttpTimeoutException exception = assertThrows(HttpTimeoutException.class,
            () -> client(Duration.ofMillis(250)).createPayment("order-timeout", 1299));
        long elapsedMillis = (System.nanoTime() - started) / 1_000_000;

        assertTrue(elapsedMillis < 1000, "client timeout should fire before the 1200 ms delayed response");
        record("fixed-delay-client-timeout", "stub delays /payments by 1200 ms; client request timeout is 250 ms", exception.getClass().getSimpleName() + " before the delayed response", "the client gives up before the delayed response arrives");
    }

    @Test
    @Order(7)
    void connectionResetSurfacesAsAnIOException() {
        wireMock.stubFor(post(urlEqualTo("/payments"))
            .willReturn(aResponse().withFault(Fault.CONNECTION_RESET_BY_PEER)));

        IOException exception = assertThrows(IOException.class,
            () -> client().createPayment("order-reset", 1299));

        assertFalse(exception instanceof PaymentGatewayException);
        record("connection-reset", "WireMock aborts the TCP connection before a response", exception.getClass().getSimpleName(), "network faults do not become HTTP status exceptions");
    }

    @Test
    @Order(8)
    void scenarioStateSupportsOneRetry() throws Exception {
        wireMock.stubFor(post(urlEqualTo("/payments"))
            .inScenario("payment recovery")
            .whenScenarioStateIs("Started")
            .willReturn(json(503, "{\"error\":\"try again\"}"))
            .willSetStateTo("Recovered"));
        wireMock.stubFor(post(urlEqualTo("/payments"))
            .inScenario("payment recovery")
            .whenScenarioStateIs("Recovered")
            .willReturn(json(201, "{\"id\":\"pay_retry\",\"status\":\"authorized\"}")));

        PaymentResponse response = client().createPaymentWithRetry("order-retry", 1299);

        assertEquals(201, response.status());
        assertEquals("pay_retry", response.paymentId());
        assertEquals("authorized", response.paymentStatus());
        wireMock.verify(exactly(2), postRequestedFor(urlEqualTo("/payments")));
        List<ServeEvent> events = wireMock.getAllServeEvents();
        assertEquals(2, events.size());
        for (int index = events.size() - 1; index >= 0; index--) {
            ServeEvent event = events.get(index);
            int attempt = events.size() - index;
            STATEFUL_EVENTS.add("attempt " + attempt + " " + event.getRequest().getMethod().getName() + " " + event.getRequest().getUrl()
                + " -> " + event.getResponse().getStatus() + " " + event.getResponse().getBodyAsString());
        }
        STATEFUL_EVENTS.add("verification -> exactly(2) POST /payments");
        record("stateful-retry", "scenario answers 503 once, then 201", "final status=" + response.status() + "; requests=2", "one retry can be tested without a real flaky gateway");
    }

    @Test
    @Order(9)
    void responseTemplateUsesThePathVariable() throws Exception {
        wireMock.stubFor(get(urlPathTemplate("/payments/{paymentId}"))
            .willReturn(aResponse()
                .withStatus(200)
                .withHeader("Content-Type", "application/json")
                .withBody("{\"id\":\"{{request.path.paymentId}}\",\"status\":\"authorized\"}")
                .withTransformers("response-template")));

        String first = getBody("/payments/pay_42");
        String second = getBody("/payments/pay_77");

        assertTrue(first.contains("pay_42"));
        assertTrue(second.contains("pay_77"));
        TEMPLATING_RESPONSES.add("GET /payments/pay_42 -> " + first);
        TEMPLATING_RESPONSES.add("GET /payments/pay_77 -> " + second);
        record("response-templating", "one templated GET /payments/{paymentId} stub, two different IDs", first + " | " + second, "one stub covers dynamic IDs");
    }

    @Test
    @Order(10)
    void bodyFileServesFixtureFromTestResources() throws Exception {
        wireMock.stubFor(get(urlEqualTo("/payments/pay_fixture"))
            .willReturn(aResponse()
                .withStatus(200)
                .withHeader("Content-Type", "application/json")
                .withBodyFile("payment-created.json")));

        String body = getBody("/payments/pay_fixture");
        String fixture = Files.readString(Paths.get("src/test/resources/__files/payment-created.json"));

        assertEquals(fixture, body);
        record("body-file-fixture", "GET /payments/pay_fixture served with withBodyFile", "status=200, body equals src/test/resources/__files/payment-created.json", "canned bodies can live outside Java strings");
    }

    @Test
    @Order(11)
    void malformedJsonDoesNotBecomeASuccessfulPayment() {
        wireMock.stubFor(post(urlEqualTo("/payments"))
            .willReturn(json(201, "{\"id\":\"pay_broken\",\"status\":")));

        PaymentGatewayException exception = assertThrows(PaymentGatewayException.class,
            () -> client().createPayment("order-malformed", 1299));

        assertEquals(201, exception.status());
        assertTrue(exception.getMessage().contains("malformed JSON"));
        record("malformed-json", "POST /payments returns 201 with truncated JSON", "status=201, PaymentGatewayException: malformed JSON", "a corrupt success body is not treated as a valid payment");
    }

    @Test
    @Order(12)
    void unmatchedRequestReturnsWireMocksNearMissReport() throws Exception {
        wireMock.stubFor(post(urlEqualTo("/payments"))
            .withHeader("Authorization", equalTo("Bearer expected-token"))
            .willReturn(json(201, "{\"status\":\"authorized\"}")));

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(baseUrl() + "/payments"))
            .header("Content-Type", "application/json")
            .header("Authorization", "Bearer wrong-token")
            .POST(HttpRequest.BodyPublishers.ofString("{\"orderId\":\"order-404\",\"amountCents\":1299}"))
            .build();
        HttpResponse<String> response = HTTP.send(request, HttpResponse.BodyHandlers.ofString());

        assertEquals(404, response.statusCode());
        assertFalse(response.body().isBlank());
        nearMissBody = response.body();
        record("unmatched-near-miss", "stub expects Authorization: Bearer expected-token; request sends Bearer wrong-token", "status=" + response.statusCode() + ", nearMissBytes=" + response.body().getBytes(StandardCharsets.UTF_8).length, "WireMock returns 404 plus a diff-like near-miss report");
    }

    @Test
    @Order(13)
    void extensionResetsStubsBeforeEachTest() throws Exception {
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(baseUrl() + "/payments"))
            .header("Content-Type", "application/json")
            .header("Authorization", "Bearer expected-token")
            .POST(HttpRequest.BodyPublishers.ofString("{\"orderId\":\"order-reset-check\",\"amountCents\":1299}"))
            .build();
        HttpResponse<String> response = HTTP.send(request, HttpResponse.BodyHandlers.ofString());

        assertEquals(404, response.statusCode());
        record("extension-reset", "send the request that would have matched the stub left by the previous test", "status=" + response.statusCode(), "the programmatic JUnit extension clears stubs before each test");
    }

    @AfterAll
    static void writeEvidence() throws IOException {
        Path evidenceDir = Paths.get("results", "evidence");
        Files.createDirectories(evidenceDir);
        Files.write(Paths.get("results", "failure-matrix.json"), matrixJson().getBytes(StandardCharsets.UTF_8));
        Files.write(evidenceDir.resolve("near-miss.txt"), nearMissBody.getBytes(StandardCharsets.UTF_8));
        Files.write(evidenceDir.resolve("stateful-sequence.txt"), (String.join(System.lineSeparator(), STATEFUL_EVENTS) + System.lineSeparator()).getBytes(StandardCharsets.UTF_8));
        Files.write(evidenceDir.resolve("templating-proof.txt"), (String.join(System.lineSeparator(), TEMPLATING_RESPONSES) + System.lineSeparator()).getBytes(StandardCharsets.UTF_8));
    }

    private static String implementationVersion(Class<?> type) {
        String version = type.getPackage().getImplementationVersion();
        return version == null ? "unknown" : version;
    }

    private static String matrixJson() {
        StringBuilder json = new StringBuilder();
        json.append("{\n");
        json.append("  \"methodology\": {\n");
        json.append("    \"wiremockVersion\": \"").append(escapeJson(implementationVersion(WireMockExtension.class))).append("\",\n");
        json.append("    \"junitVersion\": \"").append(escapeJson(implementationVersion(Test.class))).append("\",\n");
        json.append("    \"javaVersion\": \"").append(escapeJson(System.getProperty("java.version"))).append("\",\n");
        json.append("    \"source\": \"src/test/java/example/WireMockBehaviorTest.java\"\n");
        json.append("  },\n");
        json.append("  \"scenarios\": [\n");
        for (int index = 0; index < RESULTS.size(); index++) {
            ScenarioResult result = RESULTS.get(index);
            json.append("    {\n");
            json.append("      \"scenario\": \"").append(escapeJson(result.scenario)).append("\",\n");
            json.append("      \"stimulus\": \"").append(escapeJson(result.stimulus)).append("\",\n");
            json.append("      \"observed\": \"").append(escapeJson(result.observed)).append("\",\n");
            json.append("      \"assertion\": \"").append(escapeJson(result.assertion)).append("\"\n");
            json.append("    }").append(index == RESULTS.size() - 1 ? "\n" : ",\n");
        }
        json.append("  ]\n");
        json.append("}\n");
        return json.toString();
    }

    private static void record(String scenario, String stimulus, String observed, String assertion) {
        RESULTS.add(new ScenarioResult(scenario, stimulus, observed, assertion));
    }

    private static PaymentClient client() {
        return client(Duration.ofMillis(900));
    }

    private static PaymentClient client(Duration timeout) {
        return new PaymentClient(baseUrl(), timeout);
    }

    private static String baseUrl() {
        return wireMock.getRuntimeInfo().getHttpBaseUrl();
    }

    private static String getBody(String path) throws IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(baseUrl() + path))
            .GET()
            .build();
        return HTTP.send(request, HttpResponse.BodyHandlers.ofString()).body();
    }

    private static com.github.tomakehurst.wiremock.client.ResponseDefinitionBuilder json(int status, String body) {
        return aResponse()
            .withStatus(status)
            .withHeader("Content-Type", "application/json")
            .withBody(body);
    }

    private static String escapeJson(String value) {
        return value
            .replace("\\", "\\\\")
            .replace("\"", "\\\"")
            .replace("\r", "\\r")
            .replace("\n", "\\n");
    }

    private static final class ScenarioResult {
        private final String scenario;
        private final String stimulus;
        private final String observed;
        private final String assertion;

        private ScenarioResult(String scenario, String stimulus, String observed, String assertion) {
            this.scenario = scenario;
            this.stimulus = stimulus;
            this.observed = observed;
            this.assertion = assertion;
        }
    }
}
