import java.security.SecureRandom;

import org.bouncycastle.crypto.generators.OpenBSDBCrypt;

public class HashBcrypt {
    private static final int COST = 12;

    public static String hashPassword(String password) {
        byte[] salt = new byte[16];
        new SecureRandom().nextBytes(salt);
        return OpenBSDBCrypt.generate(password.toCharArray(), salt, COST);
    }

    public static boolean verifyPassword(String password, String storedHash) {
        try {
            return OpenBSDBCrypt.checkPassword(storedHash, password.toCharArray());
        } catch (RuntimeException e) {
            return false;
        }
    }

    public static void main(String[] args) {
        String stored = hashPassword("supersecret");
        System.out.println("stored format: " + stored.substring(0, 7) + "... cost=" + stored.split("\\$")[2] + " salt+hash embedded");
        System.out.println("verify correct: " + verifyPassword("supersecret", stored));
        System.out.println("verify wrong: " + verifyPassword("wrong-password", stored));
    }
}
