import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.dataformat.toml.TomlMapper;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeSet;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.tomlj.Toml;
import org.tomlj.TomlParseError;
import org.tomlj.TomlParseResult;

public class TomlLab {
    private static final Pattern POSITION = Pattern.compile("line:? (\\d+), column:? (\\d+)");
    private static final ObjectMapper JSON = new ObjectMapper();
    private static final TomlMapper TOML = new TomlMapper();

    public static void main(String[] args) throws Exception {
        Files.createDirectories(Path.of("results"));
        Map<String, Object> payload;
        if (args.length >= 2 && args[0].equals("parse")) {
            payload = parseFixture(args[1]);
        } else if (args.length >= 1 && args[0].equals("roundtrip")) {
            payload = roundtrip();
        } else {
            throw new IllegalArgumentException("usage: TomlLab parse <fixture> | roundtrip");
        }
        System.out.println("RESULT_JSON=" + JSON.writeValueAsString(payload));
    }

    private static Map<String, Object> parseFixture(String fixture) throws Exception {
        Path path = Path.of(fixture);
        Map<String, Object> payload = base("java-tomlj+jackson", fixture);
        TomlParseResult syntax = Toml.parse(path);
        if (syntax.hasErrors()) {
            List<Map<String, Object>> errors = new ArrayList<>();
            for (TomlParseError error : syntax.errors()) {
                Map<String, Object> item = new LinkedHashMap<>();
                String message = error.toString();
                item.put("message", message);
                putPosition(item, message);
                errors.add(item);
            }
            payload.put("status", "parse-error");
            payload.put("errors", errors);
            payload.put("errorCount", errors.size());
            if (fixture.endsWith("big-int.toml")) {
                payload.put("integer", orderedMap("status", "rejected", "reason", errors.get(0).get("message")));
            }
            return payload;
        }

        if (fixture.endsWith("inline-table-v1-1.toml")) {
            payload.put("tomljSyntax", "accepted");
        }
        Map<String, Object> data;
        try {
            data = TOML.readValue(path.toFile(), new TypeReference<>() {});
        } catch (Exception error) {
            String message = error.getMessage() == null ? error.getClass().getSimpleName() : error.getMessage();
            Map<String, Object> item = new LinkedHashMap<>();
            item.put("message", message);
            putPosition(item, message);
            payload.put("status", "parse-error");
            payload.put("errors", List.of(item));
            payload.put("errorCount", 1);
            payload.put("failureLayer", "jackson-databind");
            return payload;
        }
        payload.put("status", "ok");
        payload.put("errors", List.of());
        payload.put("errorCount", 0);

        if (fixture.endsWith("valid.toml")) {
            Map<String, Object> database = table(data, "database");
            List<?> servers = list(data, "servers");
            payload.put("selected", orderedMap(
                "title", data.get("title"),
                "database", database.get("host") + ":" + database.get("port"),
                "servers", servers.size()
            ));
        }
        if (fixture.endsWith("ownership-trap.toml")) {
            Map<String, Object> database = table(data, "database");
            Map<String, Object> serverTable = table(database, "server");
            List<?> servers = list(data, "servers");
            Map<String, Object> secondServer = castMap(servers.get(1));
            Map<String, Object> ownership = new LinkedHashMap<>();
            ownership.put("featuresPath", serverTable.containsKey("features") ? "database.server.features" : "missing");
            ownership.put("datesPath", secondServer.containsKey("started") ? "servers.1" : "root");
            ownership.put("rootKeys", new TreeSet<>(data.keySet()));
            ownership.put("serverKeys", new TreeSet<>(secondServer.keySet()));
            payload.put("ownership", ownership);
        }
        if (fixture.endsWith("types.toml")) {
            Map<String, Object> types = new LinkedHashMap<>();
            for (String key : new String[] {"small_int", "ratio", "float_integer", "release_date", "backup_at", "created"}) {
                Object value = data.get(key);
                types.put(key, value == null ? "missing" : value.getClass().getSimpleName());
            }
            payload.put("types", types);
            payload.put("values", data);
        }
        if (fixture.endsWith("big-int.toml")) {
            Object value = data.get("big_int");
            payload.put("integer", orderedMap(
                "status", "exact",
                "value", String.valueOf(value),
                "type", value.getClass().getSimpleName()
            ));
        }
        if (fixture.endsWith("proto.toml")) {
            payload.put("proto", orderedMap(
                "status", "accepted",
                "value", String.valueOf(data.get("__proto__"))
            ));
        }
        if (fixture.endsWith("dotted-keys.toml")) {
            Map<String, Object> database = table(data, "database");
            Map<String, Object> replica = table(database, "replica");
            Map<String, Object> server = table(data, "server");
            Map<String, Object> tls = table(server, "tls");
            payload.put("dotted", orderedMap(
                "replicaHostPath", "replica.internal".equals(replica.get("host")) ? "database.replica.host" : "missing",
                "tlsEnabledPath", Boolean.TRUE.equals(tls.get("enabled")) ? "server.tls.enabled" : "missing"
            ));
        }
        if (fixture.endsWith("literal-strings.toml")) {
            String multiline = String.valueOf(data.get("multiline_literal"));
            payload.put("literalStrings", orderedMap(
                "literalPath", data.get("literal_path"),
                "escapedPath", data.get("escaped_path"),
                "multilineLines", multiline.lines().count()
            ));
        }
        if (fixture.endsWith("inline-table-v1-1.toml")) {
            Map<String, Object> server = table(data, "server");
            Map<String, Object> tls = table(server, "tls");
            payload.put("inlineTable", orderedMap(
                "status", "accepted",
                "tlsEnabled", tls.get("enabled"),
                "alpnCount", list(tls, "alpn").size()
            ));
        }
        return payload;
    }

    private static Map<String, Object> roundtrip() throws Exception {
        Path source = Path.of("fixtures/commented.toml");
        Path target = Path.of("results/roundtrip-java-jackson.toml");
        Map<String, Object> document = TOML.readValue(source.toFile(), new TypeReference<>() {});
        Map<String, Object> server = table(document, "server");
        server.put("port", 9000);
        String rendered = TOML.writeValueAsString(document);
        Files.writeString(target, rendered);

        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("runtime", "java-jackson-tomlmapper");
        payload.put("operation", "roundtrip");
        payload.put("status", "ok");
        payload.put("commentsPreserved", rendered.contains("# development port"));
        payload.put("port", server.get("port"));
        payload.put("output", rendered);
        return payload;
    }

    private static void putPosition(Map<String, Object> item, String message) {
        Matcher position = POSITION.matcher(message);
        Integer line = null;
        Integer column = null;
        while (position.find()) {
            line = Integer.parseInt(position.group(1));
            column = Integer.parseInt(position.group(2));
        }
        item.put("line", line);
        item.put("column", column);
    }

    private static Map<String, Object> orderedMap(Object... entries) {
        Map<String, Object> map = new LinkedHashMap<>();
        for (int index = 0; index < entries.length; index += 2) {
            map.put((String) entries[index], entries[index + 1]);
        }
        return map;
    }

    private static Map<String, Object> base(String runtime, String fixture) {
        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("runtime", runtime);
        payload.put("fixture", fixture);
        return payload;
    }

    @SuppressWarnings("unchecked")
    private static Map<String, Object> castMap(Object value) {
        return (Map<String, Object>) value;
    }

    private static Map<String, Object> table(Map<String, Object> data, String key) {
        return castMap(data.get(key));
    }

    @SuppressWarnings("unchecked")
    private static List<Object> list(Map<String, Object> data, String key) {
        return (List<Object>) data.get(key);
    }
}
