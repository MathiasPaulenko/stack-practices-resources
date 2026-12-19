import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Base64;

import org.bouncycastle.crypto.generators.Argon2BytesGenerator;
import org.bouncycastle.crypto.params.Argon2Parameters;

public class HashArgon2 {
    private static final int MEMORY_COST_KIB = 65536;
    private static final int TIME_COST = 3;
    private static final int PARALLELISM = 4;
    private static final int HASH_LENGTH = 32;
    private static final int SALT_LENGTH = 16;

    public static String hashPassword(String password) {
        byte[] salt = new byte[SALT_LENGTH];
        new SecureRandom().nextBytes(salt);
        byte[] key = derive(password, salt, MEMORY_COST_KIB, TIME_COST, PARALLELISM, HASH_LENGTH);
        Base64.Encoder encoder = Base64.getEncoder().withoutPadding();
        return "$argon2id$v=19$m=" + MEMORY_COST_KIB + ",t=" + TIME_COST + ",p=" + PARALLELISM
                + "$" + encoder.encodeToString(salt) + "$" + encoder.encodeToString(key);
    }

    public static boolean verifyPassword(String password, String storedHash) {
        try {
            String[] parts = storedHash.split("\\$");
            if (parts.length != 6 || !parts[1].equals("argon2id") || !parts[2].equals("v=19")) {
                return false;
            }
            String[] parameters = parts[3].split(",");
            int memory = Integer.parseInt(parameters[0].split("=")[1]);
            int iterations = Integer.parseInt(parameters[1].split("=")[1]);
            int parallelism = Integer.parseInt(parameters[2].split("=")[1]);
            byte[] salt = Base64.getDecoder().decode(parts[4]);
            byte[] expected = Base64.getDecoder().decode(parts[5]);
            byte[] actual = derive(password, salt, memory, iterations, parallelism, expected.length);
            return MessageDigest.isEqual(actual, expected);
        } catch (RuntimeException e) {
            return false;
        }
    }

    public static boolean needsRehash(String storedHash) {
        String[] parts = storedHash.split("\\$");
        if (parts.length != 6) return true;
        return !parts[3].equals("m=" + MEMORY_COST_KIB + ",t=" + TIME_COST + ",p=" + PARALLELISM);
    }

    private static byte[] derive(String password, byte[] salt, int memoryCostKib, int timeCost, int parallelism, int hashLength) {
        Argon2Parameters parameters = new Argon2Parameters.Builder(Argon2Parameters.ARGON2_id)
                .withSalt(salt)
                .withParallelism(parallelism)
                .withMemoryAsKB(memoryCostKib)
                .withIterations(timeCost)
                .withVersion(Argon2Parameters.ARGON2_VERSION_13)
                .build();
        Argon2BytesGenerator generator = new Argon2BytesGenerator();
        generator.init(parameters);
        byte[] result = new byte[hashLength];
        generator.generateBytes(password.toCharArray(), result);
        return result;
    }

    public static void main(String[] args) {
        String stored = hashPassword("supersecret");
        System.out.println("stored format: " + stored.split("\\$")[3] + " hashLength=32 saltLength=16");
        System.out.println("verify correct: " + verifyPassword("supersecret", stored));
        System.out.println("verify wrong: " + verifyPassword("wrong-password", stored));
        System.out.println("needs rehash: " + needsRehash(stored));
    }
}
