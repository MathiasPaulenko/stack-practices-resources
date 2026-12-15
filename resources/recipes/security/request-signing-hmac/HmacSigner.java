import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.io.ByteArrayOutputStream;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

public class HmacSigner {
    private static final String UNRESERVED = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~";

    public static String uriEncode(String text) {
        StringBuilder out = new StringBuilder();
        for (byte b : text.getBytes(StandardCharsets.UTF_8)) {
            int value = b & 0xff;
            char c = (char) value;
            if (UNRESERVED.indexOf(c) >= 0) {
                out.append(c);
            } else {
                out.append('%').append(String.format("%02X", value));
            }
        }
        return out.toString();
    }

    public static String uriDecode(String text) {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        for (int i = 0; i < text.length(); i++) {
            if (text.charAt(i) == '%') {
                if (i + 2 >= text.length()) throw new IllegalArgumentException("truncated percent escape");
                bytes.write(Integer.parseInt(text.substring(i + 1, i + 3), 16));
                i += 2;
            } else {
                byte[] encoded = String.valueOf(text.charAt(i)).getBytes(StandardCharsets.UTF_8);
                bytes.write(encoded, 0, encoded.length);
            }
        }
        try {
            return StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(bytes.toByteArray()))
                .toString();
        } catch (CharacterCodingException e) {
            throw new IllegalArgumentException("invalid UTF-8 in percent-decoded query", e);
        }
    }

    public static String canonicalQuery(String query) {
        if (query.isEmpty()) return "";
        List<String[]> pairs = new ArrayList<>();
        for (String part : query.split("&", -1)) {
            int index = part.indexOf('=');
            String key = index == -1 ? part : part.substring(0, index);
            String value = index == -1 ? "" : part.substring(index + 1);
            pairs.add(new String[]{uriEncode(uriDecode(key)), uriEncode(uriDecode(value))});
        }
        pairs.sort(Comparator.<String[], String>comparing(pair -> pair[0]).thenComparing(pair -> pair[1]));
        List<String> encoded = new ArrayList<>();
        for (String[] pair : pairs) encoded.add(pair[0] + "=" + pair[1]);
        return String.join("&", encoded);
    }

    public static String canonicalString(String method, String path, String query, String timestamp, byte[] body) {
        return method.toUpperCase() + "\n" + path + "\n" + canonicalQuery(query) + "\n" + timestamp + "\n" + sha256Hex(body);
    }

    public static String sign(String secret, String method, String path, String query, String timestamp, byte[] body) {
        String canonical = canonicalString(method, path, query, timestamp, body);
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(secret.getBytes(StandardCharsets.UTF_8), "HmacSHA256"));
            return hex(mac.doFinal(canonical.getBytes(StandardCharsets.UTF_8)));
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
    }

    public static boolean verify(String secret, String method, String path, String query, String timestamp, byte[] body, String signature, Instant now, long maxAgeSeconds) {
        if (!timestamp.matches("\\d{4}-\\d{2}-\\d{2}T\\d{2}:\\d{2}:\\d{2}Z")) return false;
        Instant sentAt;
        try {
            sentAt = Instant.parse(timestamp);
        } catch (Exception e) {
            return false;
        }
        if (Math.abs(now.getEpochSecond() - sentAt.getEpochSecond()) > maxAgeSeconds) return false;
        if (signature == null) return false;
        String expected;
        try {
            expected = sign(secret, method, path, query, timestamp, body);
        } catch (IllegalArgumentException e) {
            return false;
        }
        return MessageDigest.isEqual(expected.getBytes(StandardCharsets.UTF_8), signature.toLowerCase().getBytes(StandardCharsets.UTF_8));
    }

    public static String sha256Hex(byte[] body) {
        try {
            return hex(MessageDigest.getInstance("SHA-256").digest(body));
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
    }

    private static String hex(byte[] bytes) {
        StringBuilder out = new StringBuilder();
        for (byte b : bytes) out.append(String.format("%02x", b));
        return out.toString();
    }
}
