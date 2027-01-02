package stackpractices.memoization;

import com.google.gson.Gson;
import com.google.gson.GsonBuilder;
import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import java.io.Writer;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;
import org.openjdk.jmh.results.format.ResultFormatType;
import org.openjdk.jmh.runner.Runner;
import org.openjdk.jmh.runner.options.Options;
import org.openjdk.jmh.runner.options.OptionsBuilder;

@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 3, time = 200, timeUnit = TimeUnit.MILLISECONDS)
@Measurement(iterations = 7, time = 300, timeUnit = TimeUnit.MILLISECONDS)
@Fork(1)
@State(Scope.Benchmark)
public class CopyCostBenchmark {
    private static final int[] TARGETS = {1024, 8192, 65536};
    private static final String[] SIZE_CLASSES = {"small", "medium", "large"};

    @Param({"1024", "8192", "65536"})
    public int targetBytes;

    private Map<String, Object> payload;

    @Setup(Level.Trial)
    public void setup() {
        payload = payloadForTarget(targetBytes);
    }

    @Benchmark
    public Object referenceHit() {
        return payload;
    }

    @Benchmark
    public Object copyHit() {
        return deepCopy(payload);
    }

    public static void main(String[] args) throws Exception {
        Path build = Path.of("build");
        Files.createDirectories(build);
        Path rawResults = build.resolve("jmh-copy-cost.json");
        Options options = new OptionsBuilder()
                .include(CopyCostBenchmark.class.getName())
                .resultFormat(ResultFormatType.JSON)
                .result(rawResults.toString())
                .build();
        new Runner(options).run();
        writeSummary(rawResults, build.resolve("java-copy-cost.json"));
    }

    private static void writeSummary(Path rawResults, Path output) throws Exception {
        JsonArray benchmarkResults = JsonParser.parseString(Files.readString(rawResults, StandardCharsets.UTF_8)).getAsJsonArray();
        Map<Integer, JsonObject> referenceByTarget = new LinkedHashMap<>();
        Map<Integer, JsonObject> copyByTarget = new LinkedHashMap<>();

        for (JsonElement element : benchmarkResults) {
            JsonObject result = element.getAsJsonObject();
            String benchmark = result.get("benchmark").getAsString();
            int target = Integer.parseInt(result.getAsJsonObject("params").get("targetBytes").getAsString());
            JsonObject measurement = measurementFrom(result.getAsJsonObject("primaryMetric"));
            if (benchmark.endsWith("referenceHit")) {
                referenceByTarget.put(target, measurement);
            } else if (benchmark.endsWith("copyHit")) {
                copyByTarget.put(target, measurement);
            }
        }

        JsonArray measurements = new JsonArray();
        for (int index = 0; index < TARGETS.length; index++) {
            int target = TARGETS[index];
            Map<String, Object> payload = payloadForTarget(target);
            JsonObject reference = referenceByTarget.get(target);
            JsonObject copy = copyByTarget.get(target);
            if (reference == null || copy == null) {
                throw new IllegalStateException("missing JMH result for target " + target);
            }

            JsonObject row = new JsonObject();
            row.addProperty("runtime", "java");
            row.addProperty("sizeClass", SIZE_CLASSES[index]);
            row.addProperty("targetBytes", target);
            row.addProperty("encodedBytes", toJson(payload).getBytes(StandardCharsets.UTF_8).length);
            row.addProperty("items", ((List<?>) payload.get("items")).size());
            row.add("reference", reference);
            row.add("copy", copy);
            row.addProperty("copyOverheadRatio", copy.get("medianNsPerHit").getAsDouble() / reference.get("medianNsPerHit").getAsDouble());
            measurements.add(row);
            System.out.println(
                    "java " + SIZE_CLASSES[index] + ": encodedBytes=" + row.get("encodedBytes").getAsInt()
                            + " referenceMedianNs=" + Math.round(reference.get("medianNsPerHit").getAsDouble())
                            + " copyMedianNs=" + Math.round(copy.get("medianNsPerHit").getAsDouble()));
        }

        JsonObject environment = new JsonObject();
        environment.addProperty("runtime", System.getProperty("java.version"));
        environment.addProperty("implementation", "OpenJDK JMH 1.37");
        environment.addProperty("platform", System.getProperty("os.name") + " " + System.getProperty("os.version") + " " + System.getProperty("os.arch"));
        environment.addProperty("machine", System.getProperty("os.arch"));
        environment.addProperty("processor", System.getProperty("os.arch"));
        environment.addProperty("cpuCount", Runtime.getRuntime().availableProcessors());

        JsonObject root = new JsonObject();
        root.add("environment", environment);
        root.add("measurements", measurements);
        Gson gson = new GsonBuilder().setPrettyPrinting().create();
        try (Writer writer = Files.newBufferedWriter(output, StandardCharsets.UTF_8)) {
            gson.toJson(root, writer);
            writer.write('\n');
        }
    }

    private static JsonObject measurementFrom(JsonObject primaryMetrics) {
        List<Double> samples = new ArrayList<>();
        for (JsonElement forkSamples : primaryMetrics.getAsJsonArray("rawData")) {
            for (JsonElement sample : forkSamples.getAsJsonArray()) {
                samples.add(sample.getAsDouble());
            }
        }
        double[] sorted = samples.stream().mapToDouble(Double::doubleValue).sorted().toArray();
        if (sorted.length == 0) {
            throw new IllegalStateException("JMH result has no measurement samples");
        }

        JsonArray sampleJson = new JsonArray();
        for (double sample : sorted) {
            sampleJson.add(sample);
        }
        JsonObject measurement = new JsonObject();
        measurement.addProperty("medianNsPerHit", sorted[sorted.length / 2]);
        measurement.addProperty("minNsPerHit", sorted[0]);
        measurement.addProperty("maxNsPerHit", sorted[sorted.length - 1]);
        measurement.addProperty("jmhMeanNsPerHit", primaryMetrics.get("score").getAsDouble());
        measurement.addProperty("jmhErrorNsPerHit", primaryMetrics.get("scoreError").getAsDouble());
        measurement.add("samplesNsPerHit", sampleJson);
        return measurement;
    }

    private static Map<String, Object> payloadForTarget(int targetBytes) {
        int low = 1;
        int high = 4096;
        while (low < high) {
            int middle = (low + high) / 2;
            int size = toJson(makePayload(middle)).getBytes(StandardCharsets.UTF_8).length;
            if (size < targetBytes) {
                low = middle + 1;
            } else {
                high = middle;
            }
        }
        return makePayload(low);
    }

    private static Map<String, Object> makePayload(int itemCount) {
        List<Object> items = new ArrayList<>();
        for (int index = 0; index < itemCount; index++) {
            Map<String, Object> attributes = new LinkedHashMap<>();
            attributes.put("color", "blue");
            attributes.put("size", "large");
            attributes.put("weightGrams", 100 + index);

            Map<String, Object> item = new LinkedHashMap<>();
            item.put("id", index);
            item.put("tenant", "tenant-" + (index % 8));
            item.put("sku", String.format(Locale.ROOT, "sku-%04d", index));
            item.put("active", index % 2 == 0);
            item.put("priceCents", 1000 + index);
            item.put("attributes", attributes);
            item.put("tags", Arrays.asList("cache", "memoization", "benchmark", "tag-" + (index % 16)));
            items.add(item);
        }
        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("schema", "memoization-copy-benchmark/v1");
        payload.put("items", items);
        return payload;
    }

    private static Object deepCopy(Object value) {
        if (value instanceof Map<?, ?> map) {
            Map<String, Object> copy = new LinkedHashMap<>();
            for (Map.Entry<?, ?> entry : map.entrySet()) {
                copy.put((String) deepCopy(entry.getKey()), deepCopy(entry.getValue()));
            }
            return copy;
        }
        if (value instanceof List<?> list) {
            List<Object> copy = new ArrayList<>(list.size());
            for (Object item : list) {
                copy.add(deepCopy(item));
            }
            return copy;
        }
        return value;
    }

    private static String toJson(Object value) {
        if (value == null) {
            return "null";
        }
        if (value instanceof String text) {
            return '"' + escape(text) + '"';
        }
        if (value instanceof Number || value instanceof Boolean) {
            return value.toString();
        }
        if (value instanceof Map<?, ?> map) {
            StringBuilder result = new StringBuilder("{");
            boolean first = true;
            for (Map.Entry<?, ?> entry : map.entrySet()) {
                if (!first) {
                    result.append(',');
                }
                first = false;
                result.append(toJson(entry.getKey())).append(':').append(toJson(entry.getValue()));
            }
            return result.append('}').toString();
        }
        if (value instanceof List<?> list) {
            StringBuilder result = new StringBuilder("[");
            for (int index = 0; index < list.size(); index++) {
                if (index > 0) {
                    result.append(',');
                }
                result.append(toJson(list.get(index)));
            }
            return result.append(']').toString();
        }
        throw new IllegalArgumentException("unsupported JSON value: " + value.getClass());
    }

    private static String escape(String value) {
        StringBuilder result = new StringBuilder();
        for (int index = 0; index < value.length(); index++) {
            char character = value.charAt(index);
            switch (character) {
                case '\\' -> result.append("\\\\");
                case '"' -> result.append("\\\"");
                case '\n' -> result.append("\\n");
                case '\r' -> result.append("\\r");
                case '\t' -> result.append("\\t");
                default -> result.append(character);
            }
        }
        return result.toString();
    }
}
