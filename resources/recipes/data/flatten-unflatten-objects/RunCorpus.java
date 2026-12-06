import com.github.wnameless.json.flattener.JsonFlattener;
import com.github.wnameless.json.unflattener.JsonUnflattener;
import java.io.File;
import java.time.Instant;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.ObjectMapper;
import tools.jackson.databind.json.JsonMapper;

/** Runs the shared conformance corpus with the Java implementations. */
public class RunCorpus {
  private static final ObjectMapper MAPPER = JsonMapper.builder().build();
  private static final String JSON_FLATTENER_VERSION = "0.18.5";

  private static Object materialize(JsonNode testCase) {
    JsonNode spec = testCase.get("input_spec");
    if (spec == null) return MAPPER.convertValue(testCase.get("input"), Object.class);

    String kind = spec.get("kind").asString();
    if ("chain".equals(kind)) {
      Object value = MAPPER.convertValue(spec.get("leaf"), Object.class);
      int depth = spec.get("depth").asInt();
      for (int level = depth; level >= 1; level--) {
        Map<String, Object> next = new LinkedHashMap<>();
        next.put("level" + level, value);
        value = next;
      }
      return value;
    }

    if ("circular".equals(kind)) {
      Map<String, Object> value = new LinkedHashMap<>();
      value.put("name", "cycle");
      value.put("self", value);
      return value;
    }

    throw new IllegalArgumentException("unknown input spec: " + kind);
  }

  private static Map<String, Object> result(String outcome, String detail) {
    Map<String, Object> result = new LinkedHashMap<>();
    result.put("outcome", outcome);
    result.put("match", null);
    if (detail != null) result.put("detail", detail);
    return result;
  }

  private static Map<String, Object> errorResult(Throwable error) {
    String message = error.getMessage();
    if (message == null) message = "";
    if (message.length() > 140) message = message.substring(0, 140);
    return result("error", error.getClass().getSimpleName() + ": " + message);
  }

  private static Map<String, Object> evaluateReferenceRoundTrip(Object source) {
    try {
      Map<String, Object> flattened = FlattenUtil.flatten(source);
      Object restored = FlattenUtil.unflatten(flattened);
      String outcome = restored.equals(source) ? "lossless" : "changed";
      return result(outcome, "changed".equals(outcome) ? "round-trip completed but the structure changed" : null);
    } catch (Throwable error) {
      return errorResult(error);
    }
  }

  private static Map<String, Object> evaluateReferenceUnflatten(Map<String, Object> flatInput) {
    try {
      FlattenUtil.unflatten(flatInput);
      return result("accepted", "invalid input was accepted without an error");
    } catch (Throwable error) {
      return errorResult(error);
    }
  }

  private static Map<String, Object> evaluateLibraryRoundTrip(Object source) {
    try {
      String sourceJson = MAPPER.writeValueAsString(source);
      String flattenedJson = JsonFlattener.flatten(sourceJson);
      String restoredJson = JsonUnflattener.unflatten(flattenedJson);
      JsonNode sourceNode = MAPPER.readTree(sourceJson);
      JsonNode restoredNode = MAPPER.readTree(restoredJson);
      String outcome = restoredNode.equals(sourceNode) ? "lossless" : "changed";
      return result(outcome, "changed".equals(outcome) ? "round-trip completed but the structure changed" : null);
    } catch (Throwable error) {
      return errorResult(error);
    }
  }

  private static Map<String, Object> evaluateLibraryUnflatten(Map<String, Object> flatInput) {
    try {
      JsonUnflattener.unflatten(MAPPER.writeValueAsString(flatInput));
      return result("accepted", "invalid input was accepted without an error");
    } catch (Throwable error) {
      return errorResult(error);
    }
  }

  @SuppressWarnings("unchecked")
  public static void main(String[] args) throws Exception {
    JsonNode corpus = MAPPER.readTree(new File("conformance-corpus.json"));
    List<Map<String, Object>> outputCases = new ArrayList<>();

    for (JsonNode testCase : corpus.get("cases")) {
      Map<String, Object> results = new LinkedHashMap<>();
      String operation = testCase.get("operation").asString();

      if ("round_trip".equals(operation)) {
        Object source = materialize(testCase);
        results.put("java_reference", evaluateReferenceRoundTrip(source));
        if (testCase.has("input_spec") && "circular".equals(testCase.get("input_spec").get("kind").asString())) {
          results.put("json_flattener", result("unsupported", "cyclic object graphs cannot be serialized as JSON input"));
        } else {
          results.put("json_flattener", evaluateLibraryRoundTrip(source));
        }
      } else {
        Map<String, Object> flatInput = MAPPER.convertValue(testCase.get("flat_input"), LinkedHashMap.class);
        results.put("java_reference", evaluateReferenceUnflatten(flatInput));
        results.put("json_flattener", evaluateLibraryUnflatten(flatInput));
      }

      String expected = testCase.get("expected").asString();
      for (Object value : results.values()) {
        Map<String, Object> implementationResult = (Map<String, Object>) value;
        implementationResult.put("match", expected.equals(implementationResult.get("outcome")));
      }

      Map<String, Object> outputCase = new LinkedHashMap<>();
      outputCase.put("id", testCase.get("id").asString());
      outputCase.put("operation", operation);
      outputCase.put("expected", expected);
      outputCase.put("results", results);
      outputCases.add(outputCase);
    }

    Map<String, Object> runtime = new LinkedHashMap<>();
    runtime.put("java", System.getProperty("java.version"));
    runtime.put("json-flattener", JSON_FLATTENER_VERSION);

    Map<String, Object> output = new LinkedHashMap<>();
    output.put("generated_at", Instant.now().toString());
    output.put("runtime", runtime);
    output.put("cases", outputCases);

    MAPPER.writerWithDefaultPrettyPrinter().writeValue(new File("results-java.json"), output);

    int total = 0;
    int matches = 0;
    for (Map<String, Object> outputCase : outputCases) {
      Map<String, Object> results = (Map<String, Object>) outputCase.get("results");
      for (Object value : results.values()) {
        total++;
        if (Boolean.TRUE.equals(((Map<String, Object>) value).get("match"))) matches++;
      }
    }
    System.out.println("java corpus: " + matches + "/" + total + " implementation results match the contract");
    System.out.println("wrote results-java.json");
  }
}
