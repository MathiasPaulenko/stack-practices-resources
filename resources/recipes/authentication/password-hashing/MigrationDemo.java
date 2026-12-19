import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.HexFormat;
import java.util.HashMap;
import java.util.Map;

public class MigrationDemo {
    private static final String PASSWORD = "correct horse battery staple";

    public static void main(String[] args) throws Exception {
        Map<String, String> options = parse(args);
        Path output = Path.of(options.get("output"));
        String legacy = "md5$" + md5Hex(PASSWORD);

        String[] migrated = verifyAndMigrate(PASSWORD, legacy);
        String[] wrong = verifyAndMigrate("wrong-password", legacy);
        String dummyHash = HashArgon2.hashPassword("dummy-password-for-missing-user");
        boolean dummyVerify = !HashArgon2.verifyPassword("wrong-password", dummyHash);

        String json = "{\n"
                + "  \"legacy_verified\": " + migrated[0].equals("true") + ",\n"
                + "  \"migrated_format\": \"" + migrated[1] + "\",\n"
                + "  \"wrong_password_rejected\": " + (wrong[0].equals("false") && wrong[1].equals(legacy)) + ",\n"
                + "  \"missing_user_dummy_verify\": " + dummyVerify + "\n"
                + "}\n";
        Files.writeString(output, json);
    }

    static String[] verifyAndMigrate(String password, String storedHash) throws Exception {
        if (storedHash.startsWith("md5$")) {
            if (!MessageDigest.isEqual(
                    md5Hex(password).getBytes(java.nio.charset.StandardCharsets.UTF_8),
                    storedHash.substring(4).getBytes(java.nio.charset.StandardCharsets.UTF_8))) {
                return new String[] { "false", storedHash };
            }
            return new String[] { "true", HashArgon2.hashPassword(password) };
        }
        if (HashArgon2.verifyPassword(password, storedHash)) {
            return new String[] { "true", storedHash };
        }
        return new String[] { "false", storedHash };
    }

    private static String md5Hex(String input) throws Exception {
        byte[] digest = MessageDigest.getInstance("MD5").digest(input.getBytes(java.nio.charset.StandardCharsets.UTF_8));
        return HexFormat.of().formatHex(digest);
    }

    private static Map<String, String> parse(String[] args) {
        Map<String, String> options = new HashMap<>();
        for (int i = 0; i + 1 < args.length; i += 2) {
            if (args[i].startsWith("--")) options.put(args[i].substring(2), args[i + 1]);
        }
        return options;
    }
}
