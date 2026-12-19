import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Base64;
import java.util.HexFormat;

import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.PBEKeySpec;

import org.bouncycastle.crypto.generators.Argon2BytesGenerator;
import org.bouncycastle.crypto.generators.OpenBSDBCrypt;
import org.bouncycastle.crypto.params.Argon2Parameters;

public class Quickstart {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final HexFormat HEX = HexFormat.of();
    private static final Base64.Encoder B64_ENCODER = Base64.getEncoder().withoutPadding();
    private static final Base64.Decoder B64_DECODER = Base64.getDecoder();

    public static String bcryptHash(String password) {
        byte[] salt = new byte[16];
        RANDOM.nextBytes(salt);
        return OpenBSDBCrypt.generate(password.toCharArray(), salt, 12);
    }

    public static boolean bcryptVerify(String password, String storedHash) {
        try {
            return OpenBSDBCrypt.checkPassword(storedHash, password.toCharArray());
        } catch (RuntimeException e) {
            return false;
        }
    }

    public static String argon2Hash(String password) {
        byte[] salt = new byte[16];
        RANDOM.nextBytes(salt);
        byte[] key = argon2(password, salt, 65536, 3, 4, 32);
        return "$argon2id$v=19$m=65536,t=3,p=4$"
                + B64_ENCODER.encodeToString(salt) + "$" + B64_ENCODER.encodeToString(key);
    }

    public static boolean argon2Verify(String password, String storedHash) {
        try {
            String[] parts = storedHash.split("\\$");
            if (parts.length != 6 || !parts[1].equals("argon2id") || !parts[2].equals("v=19")) return false;
            String[] parameters = parts[3].split(",");
            int memory = Integer.parseInt(parameters[0].split("=")[1]);
            int iterations = Integer.parseInt(parameters[1].split("=")[1]);
            int parallelism = Integer.parseInt(parameters[2].split("=")[1]);
            byte[] salt = B64_DECODER.decode(parts[4]);
            byte[] expected = B64_DECODER.decode(parts[5]);
            byte[] actual = argon2(password, salt, memory, iterations, parallelism, expected.length);
            return MessageDigest.isEqual(actual, expected);
        } catch (RuntimeException e) {
            return false;
        }
    }

    public static String pbkdf2Hash(String password) throws Exception {
        byte[] salt = new byte[16];
        RANDOM.nextBytes(salt);
        byte[] key = pbkdf2(password, salt, 600000, 256);
        return "pbkdf2_sha256$600000$" + HEX.formatHex(salt) + "$" + HEX.formatHex(key);
    }

    public static boolean pbkdf2Verify(String password, String storedHash) {
        try {
            String[] parts = storedHash.split("\\$");
            if (parts.length != 4 || !parts[0].equals("pbkdf2_sha256")) return false;
            byte[] salt = HEX.parseHex(parts[2]);
            byte[] expected = HEX.parseHex(parts[3]);
            byte[] actual = pbkdf2(password, salt, Integer.parseInt(parts[1]), expected.length * 8);
            return MessageDigest.isEqual(actual, expected);
        } catch (Exception e) {
            return false;
        }
    }

    private static byte[] argon2(String password, byte[] salt, int memoryKiB, int iterations, int parallelism, int hashLength) {
        Argon2Parameters parameters = new Argon2Parameters.Builder(Argon2Parameters.ARGON2_id)
                .withSalt(salt)
                .withMemoryAsKB(memoryKiB)
                .withIterations(iterations)
                .withParallelism(parallelism)
                .withVersion(Argon2Parameters.ARGON2_VERSION_13)
                .build();
        Argon2BytesGenerator generator = new Argon2BytesGenerator();
        generator.init(parameters);
        byte[] result = new byte[hashLength];
        generator.generateBytes(password.toCharArray(), result);
        return result;
    }

    private static byte[] pbkdf2(String password, byte[] salt, int iterations, int keyLengthBits) throws Exception {
        PBEKeySpec spec = new PBEKeySpec(password.toCharArray(), salt, iterations, keyLengthBits);
        return SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256").generateSecret(spec).getEncoded();
    }

    public static void main(String[] args) throws Exception {
        String password = "supersecret";
        String bcrypt = bcryptHash(password);
        System.out.println("bcrypt: correct=" + bcryptVerify(password, bcrypt) + " wrong=" + bcryptVerify("wrong-password", bcrypt));
        String argon2 = argon2Hash(password);
        System.out.println("argon2id: correct=" + argon2Verify(password, argon2) + " wrong=" + argon2Verify("wrong-password", argon2));
        String pbkdf2 = pbkdf2Hash(password);
        System.out.println("pbkdf2: correct=" + pbkdf2Verify(password, pbkdf2) + " wrong=" + pbkdf2Verify("wrong-password", pbkdf2));
    }
}
