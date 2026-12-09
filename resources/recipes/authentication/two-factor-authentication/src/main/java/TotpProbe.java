import dev.samstevens.totp.code.DefaultCodeGenerator;
import dev.samstevens.totp.code.DefaultCodeVerifier;
import dev.samstevens.totp.code.HashingAlgorithm;
import dev.samstevens.totp.time.TimeProvider;

public class TotpProbe {
    private static final String SECRET = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ";

    private static DefaultCodeVerifier verifier(long epoch, int discrepancy) {
        TimeProvider fixed = () -> epoch;
        DefaultCodeVerifier verifier = new DefaultCodeVerifier(new DefaultCodeGenerator(HashingAlgorithm.SHA1, 8), fixed);
        verifier.setAllowedTimePeriodDiscrepancy(discrepancy);
        return verifier;
    }

    private static String outcome(boolean value) {
        return value ? "accepted" : "rejected";
    }

    private static String fullwidth(String ascii) {
        StringBuilder out = new StringBuilder();
        for (char c : ascii.toCharArray()) out.append((char) (0xFF10 + (c - '0')));
        return out.toString();
    }

    public static void main(String[] args) throws Exception {
        DefaultCodeGenerator generator = new DefaultCodeGenerator(HashingAlgorithm.SHA1, 8);
        String rfcToken = generator.generate(SECRET, 1);
        boolean rfcVerify = verifier(59, 0).isValidCode(SECRET, "94287082");
        String previousToken = generator.generate(SECRET, 0);
        boolean strictPrevious = verifier(59, 0).isValidCode(SECRET, previousToken);
        boolean tolerantPrevious = verifier(59, 1).isValidCode(SECRET, previousToken);
        boolean rawReplayFirst = verifier(59, 0).isValidCode(SECRET, rfcToken);
        boolean rawReplaySecond = verifier(59, 0).isValidCode(SECRET, rfcToken);
        boolean fullwidth = verifier(59, 0).isValidCode(SECRET, fullwidth(rfcToken));
        boolean lowercase = verifier(59, 0).isValidCode(SECRET.toLowerCase(), rfcToken);
        boolean padded = verifier(59, 0).isValidCode(SECRET + "====", rfcToken);

        DefaultCodeGenerator shaGenerator = new DefaultCodeGenerator(HashingAlgorithm.SHA256, 8);
        String shaToken = shaGenerator.generate(SECRET, 0);
        TimeProvider fixed = () -> 59;
        DefaultCodeVerifier shaVerifier = new DefaultCodeVerifier(shaGenerator, fixed);
        shaVerifier.setTimePeriod(60);
        shaVerifier.setAllowedTimePeriodDiscrepancy(0);
        boolean shaRoundtrip = shaVerifier.isValidCode(SECRET, shaToken);

        System.out.println("{");
        System.out.println("  \"library\": \"dev.samstevens.totp:totp\",");
        System.out.println("  \"version\": \"1.7.1\",");
        System.out.println("  \"rfc_vector_sha1_t59\": \"" + rfcToken + "\",");
        System.out.println("  \"rfc_vector_sha1_t59_valid\": " + rfcVerify + ",");
        System.out.println("  \"strict_rejects_previous_step\": " + !strictPrevious + ",");
        System.out.println("  \"tolerance_accepts_previous_step\": " + tolerantPrevious + ",");
        System.out.println("  \"raw_verifier_accepts_same_code_twice\": " + (rawReplayFirst && rawReplaySecond) + ",");
        System.out.println("  \"fullwidth_digits\": \"" + outcome(fullwidth) + "\",");
        System.out.println("  \"lowercase_secret\": \"" + outcome(lowercase) + "\",");
        System.out.println("  \"excess_base32_padding\": \"" + outcome(padded) + "\",");
        System.out.println("  \"sha256_8digit_period60_roundtrip\": " + shaRoundtrip + ",");
        System.out.println("  \"sha256_8digit_period60_token\": \"" + shaToken + "\",");
        System.out.println("  \"tolerance_unit\": \"time steps\",");
        System.out.println("  \"replay_key_api\": \"none: isValidCode returns only boolean\"");
        System.out.println("}");
    }
}
