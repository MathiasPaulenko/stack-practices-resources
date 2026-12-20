package example;

import com.github.tomakehurst.wiremock.WireMockServer;

import java.io.IOException;
import java.net.http.HttpTimeoutException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.time.Duration;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.stream.Collectors;
import java.util.List;
import java.util.Locale;

import static com.github.tomakehurst.wiremock.client.WireMock.aResponse;
import static com.github.tomakehurst.wiremock.client.WireMock.post;
import static com.github.tomakehurst.wiremock.client.WireMock.urlEqualTo;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.wireMockConfig;

/**
 * Measures how much margin the client timeout has against a delayed WireMock response.
 * Not a test: a measurement probe executed by run_evidence.py. Writes the raw dataset
 * and a summary so the recipe can quote quantified margins instead of a qualitative
 * "the timeout fires first".
 */
public final class TimeoutMarginProbe {

    private static final int SERVER_DELAY_MS = 1200;
    private static final int CLIENT_TIMEOUT_MS = 250;
    private static final int WARMUP_RUNS = 3;
    private static final int MEASURED_RUNS = 25;

    private TimeoutMarginProbe() {
    }

    public static void main(String[] args) throws Exception {
        Path outputDir = Paths.get(args.length > 0 ? args[0] : "results");

        WireMockServer server = new WireMockServer(wireMockConfig().dynamicPort());
        server.start();
        try {
            server.stubFor(post(urlEqualTo("/payments"))
                .willReturn(aResponse()
                    .withStatus(201)
                    .withHeader("Content-Type", "application/json")
                    .withBody("{\"id\":\"pay_probe\",\"status\":\"authorized\"}")
                    .withFixedDelay(SERVER_DELAY_MS)));

            PaymentClient client = new PaymentClient(server.baseUrl(), Duration.ofMillis(CLIENT_TIMEOUT_MS));

            for (int warmup = 0; warmup < WARMUP_RUNS; warmup++) {
                runOnce(client);
            }

            List<Double> elapsed = new ArrayList<>();
            int timeouts = 0;
            int unexpected = 0;
            for (int run = 1; run <= MEASURED_RUNS; run++) {
                Long measurement = runOnce(client);
                if (measurement == null) {
                    unexpected++;
                    elapsed.add(null);
                } else {
                    timeouts++;
                    elapsed.add(measurement / 1_000_000.0);
                }
            }

            List<Double> sorted = elapsed.stream()
                .filter(java.util.Objects::nonNull)
                .sorted(Comparator.naturalOrder())
                .collect(Collectors.toList());
            double min = sorted.get(0);
            double max = sorted.get(sorted.size() - 1);
            double mean = sorted.stream().mapToDouble(Double::doubleValue).average().orElseThrow();
            double median = percentile(sorted, 50);
            double p95 = percentile(sorted, 95);
            boolean allBeforeDelay = max < SERVER_DELAY_MS;

            StringBuilder csv = new StringBuilder("run,elapsed_ms\n");
            for (int i = 0; i < elapsed.size(); i++) {
                Double value = elapsed.get(i);
                csv.append(i + 1).append(',');
                if (value != null) {
                    csv.append(String.format(Locale.ROOT, "%.1f", value));
                }
                csv.append('\n');
            }
            Files.createDirectories(outputDir);
            Files.writeString(outputDir.resolve("timeout-margin.csv"), csv.toString(), StandardCharsets.UTF_8);

            String summary = String.format(Locale.ROOT,
                "{\n"
                    + "  \"measuredAt\": \"%s\",\n"
                    + "  \"clientTimeoutMs\": %d,\n"
                    + "  \"serverDelayMs\": %d,\n"
                    + "  \"warmupRuns\": %d,\n"
                    + "  \"measuredRuns\": %d,\n"
                    + "  \"timeouts\": %d,\n"
                    + "  \"unexpectedOutcomes\": %d,\n"
                    + "  \"minMs\": %.1f,\n"
                    + "  \"maxMs\": %.1f,\n"
                    + "  \"meanMs\": %.1f,\n"
                    + "  \"medianMs\": %.1f,\n"
                    + "  \"p95Ms\": %.1f,\n"
                    + "  \"allTimeoutsBeforeDelayedResponse\": %s,\n"
                    + "  \"javaVersion\": \"%s\"\n"
                    + "}\n",
                LocalDate.now(), CLIENT_TIMEOUT_MS, SERVER_DELAY_MS, WARMUP_RUNS, MEASURED_RUNS,
                timeouts, unexpected, min, max, mean, median, p95, allBeforeDelay,
                System.getProperty("java.version"));
            Files.writeString(outputDir.resolve("timeout-margin-summary.json"), summary, StandardCharsets.UTF_8);

            System.out.printf(Locale.ROOT,
                "timeout margin: %d/%d timeouts; min=%.1fms max=%.1fms mean=%.1fms vs server delay %dms%n",
                timeouts, MEASURED_RUNS, min, max, mean, SERVER_DELAY_MS);
            if (!allBeforeDelay || unexpected > 0) {
                System.out.println("WARNING: invariant broken — a run escaped the expected ordering");
                System.exit(1);
            }
        } finally {
            server.stop();
        }
    }

    /** Returns elapsed nanoseconds when the call times out as expected, null otherwise. */
    private static Long runOnce(PaymentClient client) {
        long start = System.nanoTime();
        try {
            client.createPayment("order-probe", 1299);
            return null;
        } catch (HttpTimeoutException timeout) {
            return System.nanoTime() - start;
        } catch (IOException | InterruptedException unexpected) {
            return null;
        }
    }

    private static double percentile(List<Double> sorted, int percentile) {
        if (sorted.size() == 1) {
            return sorted.get(0);
        }
        double rank = (percentile / 100.0) * (sorted.size() - 1);
        int low = (int) Math.floor(rank);
        int high = Math.min(low + 1, sorted.size() - 1);
        double fraction = rank - low;
        return sorted.get(low) + fraction * (sorted.get(high) - sorted.get(low));
    }
}
