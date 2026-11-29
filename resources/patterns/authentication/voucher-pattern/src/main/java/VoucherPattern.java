import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.List;
import java.util.Map;

public class VoucherPattern {

    static final String SECRET = "shared-secret-key-between-services";

    record Voucher(String issuer, String subject, Map<String, Object> claims,
                   long issuedAt, long expiresAt) {}

    static String claimsToJson(Map<String, Object> claims) {
        StringBuilder sb = new StringBuilder("{");
        claims.forEach((k, v) -> {
            if (sb.length() > 1) sb.append(",");
            sb.append("\"").append(k).append("\":");
            if (v instanceof List<?> list) {
                sb.append("[");
                for (int i = 0; i < list.size(); i++) {
                    if (i > 0) sb.append(",");
                    sb.append("\"").append(list.get(i)).append("\"");
                }
                sb.append("]");
            } else {
                sb.append("\"").append(v).append("\"");
            }
        });
        return sb.append("}").toString();
    }

    static String signVoucher(Voucher v) throws Exception {
        String payload = String.format(
            "{\"issuer\":\"%s\",\"subject\":\"%s\",\"claims\":%s,\"issuedAt\":%d,\"expiresAt\":%d}",
            v.issuer(), v.subject(), claimsToJson(v.claims()), v.issuedAt(), v.expiresAt()
        );
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(SECRET.getBytes(), "HmacSHA256"));
        byte[] sig = mac.doFinal(payload.getBytes(StandardCharsets.UTF_8));
        String payloadB64 = Base64.getUrlEncoder().withoutPadding().encodeToString(payload.getBytes());
        String sigB64 = Base64.getUrlEncoder().withoutPadding().encodeToString(sig);
        return payloadB64 + "." + sigB64;
    }

    static boolean verifyVoucher(String token) throws Exception {
        String[] parts = token.split("\.");
        if (parts.length != 2) return false;

        byte[] payload = Base64.getUrlDecoder().decode(parts[0]);
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(SECRET.getBytes(), "HmacSHA256"));
        byte[] expectedSig = mac.doFinal(payload);
        byte[] actualSig = Base64.getUrlDecoder().decode(parts[1]);
        if (!java.security.MessageDigest.isEqual(expectedSig, actualSig)) return false;

        // Expiry lives in the payload — extract it without pulling in a JSON lib
        String json = new String(payload, StandardCharsets.UTF_8);
        var m = java.util.regex.Pattern.compile("\"expiresAt\":(\d+)").matcher(json);
        return m.find() && System.currentTimeMillis() / 1000 <= Long.parseLong(m.group(1));
    }

    public static void main(String[] args) throws Exception {
        Voucher v = new Voucher(
            "auth-service", "user-123",
            Map.of("permissions", List.of("read:reports")),
            System.currentTimeMillis() / 1000,
            System.currentTimeMillis() / 1000 + 300
        );

        String token = signVoucher(v);
        System.out.println("Valid: " + verifyVoucher(token));
        System.out.println("Tampered: " + verifyVoucher(token.substring(0, token.length() - 4) + "AAAA"));
    }
}
