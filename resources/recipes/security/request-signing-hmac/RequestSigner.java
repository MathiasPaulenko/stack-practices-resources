import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;

public class RequestSigner extends HmacSigner {
    private static byte[] decode64(String value) {
        return java.util.Base64.getDecoder().decode(value);
    }

    private static String jsonEscape(String value) {
        StringBuilder out = new StringBuilder();
        for (int i = 0; i < value.length(); i++) {
            char c = value.charAt(i);
            switch (c) {
                case '\\': out.append("\\\\"); break;
                case '"': out.append("\\\""); break;
                case '\n': out.append("\\n"); break;
                case '\r': out.append("\\r"); break;
                case '\t': out.append("\\t"); break;
                default:
                    if (c < 0x20) out.append(String.format("\\u%04x", (int) c));
                    else out.append(c);
            }
        }
        return out.toString();
    }

    private static void conformance(String file) throws Exception {
        StringBuilder json = new StringBuilder("[");
        boolean first = true;
        for (String line : Files.readAllLines(Path.of(file), StandardCharsets.UTF_8)) {
            if (line.isEmpty() || line.startsWith("#")) continue;
            String[] fields = line.split("\\t", -1);
            String id = fields[0];
            String secret = new String(decode64(fields[1]), StandardCharsets.UTF_8);
            String method = fields[2];
            String path = new String(decode64(fields[3]), StandardCharsets.UTF_8);
            String query = new String(decode64(fields[4]), StandardCharsets.UTF_8);
            String timestamp = fields[5];
            byte[] body = decode64(fields[6]);
            String canonical = new String(decode64(fields[7]), StandardCharsets.UTF_8);
            String signature = fields[8];
            String gotCanonical = canonicalString(method, path, query, timestamp, body);
            String gotSignature = sign(secret, method, path, query, timestamp, body);
            boolean verify = verify(secret, method, path, query, timestamp, body, signature, Instant.parse(timestamp), 300);
            if (!first) json.append(',');
            first = false;
            json.append("{\"id\":\"").append(jsonEscape(id)).append("\",")
                .append("\"canonical\":\"").append(jsonEscape(gotCanonical)).append("\",")
                .append("\"canonicalMatches\":").append(gotCanonical.equals(canonical)).append(',')
                .append("\"signature\":\"").append(gotSignature).append("\",")
                .append("\"signatureMatches\":").append(gotSignature.equals(signature)).append(',')
                .append("\"verify\":").append(verify).append('}');
        }
        json.append(']');
        System.out.println(json);
    }

    private static void edgeCases(String file) throws Exception {
        StringBuilder json = new StringBuilder("[");
        boolean first = true;
        for (String line : Files.readAllLines(Path.of(file), StandardCharsets.UTF_8)) {
            if (line.isEmpty() || line.startsWith("#")) continue;
            String[] fields = line.split("\\t", -1);
            String id = fields[0];
            String secret = new String(decode64(fields[1]), StandardCharsets.UTF_8);
            String method = fields[2];
            String path = new String(decode64(fields[3]), StandardCharsets.UTF_8);
            String query = new String(decode64(fields[4]), StandardCharsets.UTF_8);
            String timestamp = fields[5];
            String now = fields[6];
            byte[] body = decode64(fields[7]);
            String signature = fields[8];
            boolean expected = Boolean.parseBoolean(fields[9]);
            boolean actual = false;
            boolean threw = false;
            try {
                actual = verify(secret, method, path, query, timestamp, body, signature, Instant.parse(now), 300);
            } catch (Exception e) {
                threw = true;
            }
            boolean pass = !threw && actual == expected;
            if (!first) json.append(',');
            first = false;
            json.append("{\"id\":\"").append(jsonEscape(id)).append("\",")
                .append("\"expected\":").append(expected).append(',')
                .append("\"actual\":").append(actual).append(',')
                .append("\"threw\":").append(threw).append(',')
                .append("\"pass\":").append(pass).append('}');
        }
        json.append(']');
        System.out.println(json);
    }

    public static void main(String[] args) throws Exception {
        if (args.length == 2 && args[0].equals("--conformance")) {
            conformance(args[1]);
            return;
        }
        if (args.length == 2 && args[0].equals("--edge-cases")) {
            edgeCases(args[1]);
            return;
        }
        byte[] body = "{\"item\":\"book\",\"qty\":1}".getBytes(StandardCharsets.UTF_8);
        String timestamp = "2025-01-02T03:04:05Z";
        String signature = sign("test-secret", "POST", "/api/orders", "b=two%20words&a=1&a=2", timestamp, body);
        System.out.println(signature);
        System.out.println(verify("test-secret", "POST", "/api/orders", "a=2&a=1&b=two%20words", timestamp, body, signature, Instant.parse(timestamp), 300));
    }
}
