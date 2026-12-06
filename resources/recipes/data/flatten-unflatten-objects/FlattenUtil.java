import java.util.ArrayList;
import java.util.IdentityHashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import tools.jackson.databind.ObjectMapper;
import tools.jackson.databind.json.JsonMapper;

/** Reference implementation for the typed-bracket path contract. */
public class FlattenUtil {
  private static final ObjectMapper MAPPER = JsonMapper.builder().build();
  private static final java.util.regex.Pattern SAFE_KEY = java.util.regex.Pattern.compile("^[A-Za-z_][A-Za-z0-9_-]*$");
  private static final Object MISSING = new Object();

  public static class PathContractError extends IllegalArgumentException {
    public PathContractError(String message) {
      super(message);
    }

    public PathContractError(String message, Throwable cause) {
      super(message, cause);
    }
  }

  public static class DepthLimitError extends PathContractError {
    public DepthLimitError(String message) {
      super(message);
    }
  }

  public static class CircularReferenceError extends PathContractError {
    public CircularReferenceError(String message) {
      super(message);
    }
  }

  public static class PathConflictError extends PathContractError {
    public PathConflictError(String message) {
      super(message);
    }
  }

  static final class Segment {
    final String kind;
    final String key;
    final int index;

    private Segment(String kind, String key, int index) {
      this.kind = kind;
      this.key = key;
      this.index = index;
    }

    static Segment key(String key) {
      return new Segment("key", key, -1);
    }

    static Segment index(int index) {
      return new Segment("index", null, index);
    }

    boolean isKey() {
      return "key".equals(kind);
    }
  }

  private static String quoteKey(String key) {
    try {
      return "[" + MAPPER.writeValueAsString(key) + "]";
    } catch (Exception error) {
      throw new PathContractError("cannot encode object key", error);
    }
  }

  public static String renderPath(List<Segment> segments) {
    if (segments.isEmpty()) throw new PathContractError("cannot render an empty path");

    StringBuilder rendered = new StringBuilder();
    for (Segment segment : segments) {
      if (!segment.isKey()) {
        rendered.append('[').append(segment.index).append(']');
        continue;
      }

      if (SAFE_KEY.matcher(segment.key).matches()) {
        if (rendered.length() > 0) rendered.append('.');
        rendered.append(segment.key);
      } else {
        rendered.append(quoteKey(segment.key));
      }
    }
    return rendered.toString();
  }

  private static int quotedStringEnd(String path, int quoteStart) {
    boolean escaped = false;
    for (int index = quoteStart + 1; index < path.length(); index++) {
      char current = path.charAt(index);
      if (escaped) {
        escaped = false;
      } else if (current == '\\') {
        escaped = true;
      } else if (current == '"') {
        return index;
      }
    }
    return -1;
  }

  public static List<Segment> parsePath(String path) {
    if (path == null || path.isEmpty()) throw new PathContractError("path must be a non-empty string");

    List<Segment> segments = new ArrayList<>();
    int index = 0;
    boolean allowBareKey = true;

    while (index < path.length()) {
      char current = path.charAt(index);

      if (current == '.') {
        if (allowBareKey) throw new PathContractError("unexpected dot in path " + path);
        allowBareKey = true;
        index++;
        if (index >= path.length()) throw new PathContractError("path cannot end with a dot: " + path);
        continue;
      }

      if (current == '[') {
        if (index + 1 < path.length() && path.charAt(index + 1) == '"') {
          int quoteEnd = quotedStringEnd(path, index + 1);
          if (quoteEnd < 0 || quoteEnd + 1 >= path.length() || path.charAt(quoteEnd + 1) != ']') {
            throw new PathContractError("unclosed quoted key in path " + path);
          }
          String token = path.substring(index + 1, quoteEnd + 1);
          try {
            segments.add(Segment.key(MAPPER.readValue(token, String.class)));
          } catch (Exception error) {
            throw new PathContractError("invalid quoted key in path " + path, error);
          }
          index = quoteEnd + 2;
        } else {
          int end = index + 1;
          while (end < path.length() && Character.isDigit(path.charAt(end))) end++;
          String digits = path.substring(index + 1, end);
          if (digits.isEmpty() || end >= path.length() || path.charAt(end) != ']') {
            throw new PathContractError("invalid array index in path " + path);
          }
          if (digits.length() > 1 && digits.startsWith("0")) {
            throw new PathContractError("array index cannot have leading zeros in path " + path);
          }
          segments.add(Segment.index(Integer.parseInt(digits)));
          index = end + 1;
        }
        allowBareKey = false;
        continue;
      }

      if (!allowBareKey) throw new PathContractError("missing dot before object key in path " + path);

      int end = index;
      while (end < path.length() && path.charAt(end) != '.' && path.charAt(end) != '[') end++;
      String key = path.substring(index, end);
      if (!SAFE_KEY.matcher(key).matches()) {
        throw new PathContractError("object key must be quoted in path " + path + ": " + key);
      }
      segments.add(Segment.key(key));
      index = end;
      allowBareKey = false;
    }

    if (allowBareKey) throw new PathContractError("path cannot end with a dot: " + path);
    return segments;
  }

  private static boolean isJsonScalar(Object value) {
    if (value == null || value instanceof String || value instanceof Boolean) return true;
    if (!(value instanceof Number)) return false;
    if (value instanceof Double) return !((Double) value).isNaN() && !((Double) value).isInfinite();
    if (value instanceof Float) return !((Float) value).isNaN() && !((Float) value).isInfinite();
    return true;
  }

  private static boolean isContainer(Object value) {
    return value instanceof Map || value instanceof List;
  }

  private static int containerSize(Object value) {
    return value instanceof Map ? ((Map<?, ?>) value).size() : ((List<?>) value).size();
  }

  public static Map<String, Object> flatten(Object input) {
    return flatten(input, 32, true);
  }

  public static Map<String, Object> flatten(Object input, int maxDepth, boolean preserveEmpty) {
    if (!isContainer(input)) throw new PathContractError("root value must be an object or an array");
    if (containerSize(input) == 0) {
      throw new PathContractError("empty root containers cannot be represented without metadata");
    }

    Map<String, Object> result = new LinkedHashMap<>();
    IdentityHashMap<Object, Boolean> activeContainers = new IdentityHashMap<>();
    flattenValue(input, new ArrayList<>(), result, activeContainers, maxDepth, preserveEmpty);
    return result;
  }

  @SuppressWarnings("unchecked")
  private static void flattenValue(Object value, List<Segment> segments, Map<String, Object> result,
      IdentityHashMap<Object, Boolean> activeContainers, int maxDepth, boolean preserveEmpty) {
    if (segments.size() > maxDepth) throw new DepthLimitError("path depth exceeds " + maxDepth);

    if (isContainer(value)) {
      if (activeContainers.containsKey(value)) throw new CircularReferenceError("circular reference detected");
      if (containerSize(value) == 0) {
        if (!preserveEmpty) return;
        if (segments.isEmpty()) {
          throw new PathContractError("empty root containers cannot be represented without metadata");
        }
        result.put(renderPath(segments), value instanceof Map ? new LinkedHashMap<>() : new ArrayList<>());
        return;
      }

      activeContainers.put(value, Boolean.TRUE);
      try {
        if (value instanceof Map) {
          for (Map.Entry<?, ?> entry : ((Map<?, ?>) value).entrySet()) {
            if (!(entry.getKey() instanceof String)) throw new PathContractError("object keys must be strings");
            List<Segment> childSegments = new ArrayList<>(segments);
            childSegments.add(Segment.key((String) entry.getKey()));
            flattenValue(entry.getValue(), childSegments, result, activeContainers, maxDepth, preserveEmpty);
          }
        } else {
          List<Object> list = (List<Object>) value;
          for (int index = 0; index < list.size(); index++) {
            List<Segment> childSegments = new ArrayList<>(segments);
            childSegments.add(Segment.index(index));
            flattenValue(list.get(index), childSegments, result, activeContainers, maxDepth, preserveEmpty);
          }
        }
      } finally {
        activeContainers.remove(value);
      }
      return;
    }

    if (!isJsonScalar(value)) {
      throw new PathContractError("non-JSON leaf type: " + value.getClass().getName());
    }
    if (segments.isEmpty()) throw new PathContractError("scalar root values cannot be represented as paths");
    result.put(renderPath(segments), value);
  }

  private static Object containerFor(Segment segment) {
    return segment.isKey() ? new LinkedHashMap<String, Object>() : new ArrayList<Object>();
  }

  private static void validateFlatValue(Object value) {
    if (isJsonScalar(value)) return;
    if (isContainer(value) && containerSize(value) == 0) return;
    throw new PathContractError("flat values must be JSON scalars or empty containers");
  }

  private static void assertNoMissingSlots(Object value) {
    if (value instanceof List) {
      for (Object item : (List<?>) value) {
        if (item == MISSING) throw new PathConflictError("array paths cannot skip indexes");
        assertNoMissingSlots(item);
      }
    } else if (value instanceof Map) {
      for (Object item : ((Map<?, ?>) value).values()) assertNoMissingSlots(item);
    }
  }

  @SuppressWarnings("unchecked")
  private static void setPath(Object root, List<Segment> segments, Object value) {
    Object node = root;

    for (int position = 0; position < segments.size(); position++) {
      Segment segment = segments.get(position);
      boolean isLast = position == segments.size() - 1;

      if (segment.isKey()) {
        if (!(node instanceof Map)) throw new PathConflictError("object key conflicts with an array or scalar path");
        Map<String, Object> objectNode = (Map<String, Object>) node;
        if (isLast) {
          if (objectNode.containsKey(segment.key)) {
            throw new PathConflictError("duplicate or conflicting path at " + segment.key);
          }
          objectNode.put(segment.key, value);
          return;
        }

        Segment nextSegment = segments.get(position + 1);
        if (!objectNode.containsKey(segment.key)) objectNode.put(segment.key, containerFor(nextSegment));
        Object child = objectNode.get(segment.key);
        boolean expectedArray = !nextSegment.isKey();
        if ((child instanceof List) != expectedArray || (!expectedArray && !(child instanceof Map))) {
          throw new PathConflictError("path conflict at object key " + segment.key);
        }
        node = child;
        continue;
      }

      if (!(node instanceof List)) throw new PathConflictError("array index conflicts with an object or scalar path");
      List<Object> arrayNode = (List<Object>) node;
      while (arrayNode.size() <= segment.index) arrayNode.add(MISSING);

      if (isLast) {
        if (arrayNode.get(segment.index) != MISSING) {
          throw new PathConflictError("duplicate or conflicting path at index " + segment.index);
        }
        arrayNode.set(segment.index, value);
        return;
      }

      Segment nextSegment = segments.get(position + 1);
      if (arrayNode.get(segment.index) == MISSING) arrayNode.set(segment.index, containerFor(nextSegment));
      Object child = arrayNode.get(segment.index);
      boolean expectedArray = !nextSegment.isKey();
      if ((child instanceof List) != expectedArray || (!expectedArray && !(child instanceof Map))) {
        throw new PathConflictError("path conflict at array index " + segment.index);
      }
      node = child;
    }
  }

  public static Object unflatten(Map<String, Object> flat) {
    return unflatten(flat, 32);
  }

  public static Object unflatten(Map<String, Object> flat, int maxDepth) {
    if (flat == null || flat.isEmpty()) throw new PathContractError("flat input must be a non-empty object");

    Object root = null;
    for (Map.Entry<String, Object> entry : flat.entrySet()) {
      List<Segment> segments = parsePath(entry.getKey());
      if (segments.size() > maxDepth) throw new DepthLimitError("path depth exceeds " + maxDepth);
      validateFlatValue(entry.getValue());

      if (root == null) {
        root = segments.get(0).isKey() ? new LinkedHashMap<String, Object>() : new ArrayList<Object>();
      } else if ((!segments.get(0).isKey()) != (root instanceof List)) {
        throw new PathConflictError("root object and root array paths cannot be mixed");
      }
      setPath(root, segments, entry.getValue());
    }

    assertNoMissingSlots(root);
    return root;
  }

  @SuppressWarnings("unchecked")
  public static void main(String[] args) throws Exception {
    Object nested = MAPPER.readValue(new java.io.File("sample.json"), Object.class);
    Map<String, Object> flattened = flatten(nested);
    System.out.println("=== Flattened ===");
    for (Map.Entry<String, Object> entry : flattened.entrySet()) {
      System.out.println("  " + entry.getKey() + ": " + entry.getValue());
    }

    Object restored = unflatten(flattened);
    System.out.println("\n=== Round-trip ===");
    System.out.println(MAPPER.writerWithDefaultPrettyPrinter().writeValueAsString(restored));
    if (!restored.equals(nested)) {
      System.err.println("round-trip changed the input");
      System.exit(1);
    }
    System.out.println("\nOK - lossless round-trip");
  }
}
