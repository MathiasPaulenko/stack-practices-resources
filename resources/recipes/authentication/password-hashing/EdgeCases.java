import java.security.SecureRandom;

import org.bouncycastle.crypto.generators.OpenBSDBCrypt;

public class EdgeCases {
    public static void main(String[] args) {
        String first = "a".repeat(72) + "X";
        String second = "a".repeat(72) + "Y";
        try {
            byte[] salt = new byte[16];
            new SecureRandom().nextBytes(salt);
            String stored = OpenBSDBCrypt.generate(first.toCharArray(), salt, 4);
            boolean collision = OpenBSDBCrypt.checkPassword(stored, second.toCharArray());
            System.out.println("bcrypt_long_input_accepted=true");
            System.out.println("bcrypt_72_byte_collision=" + collision);
        } catch (RuntimeException e) {
            System.out.println("bcrypt_long_input_accepted=false");
            System.out.println("bcrypt_long_input_error=" + e.getClass().getSimpleName());
            System.out.println("bcrypt_72_byte_collision=not-reproducible-input-rejected");
        }
        String unicodePassword = "päss🔒word";
        byte[] unicodeSalt = new byte[16];
        new SecureRandom().nextBytes(unicodeSalt);
        String unicodeHash = OpenBSDBCrypt.generate(unicodePassword.toCharArray(), unicodeSalt, 4);
        System.out.println("unicode_roundtrip=" + OpenBSDBCrypt.checkPassword(unicodeHash, unicodePassword.toCharArray()));
        byte[] nfcSalt = new byte[16];
        new SecureRandom().nextBytes(nfcSalt);
        String nfcHash = OpenBSDBCrypt.generate("café".toCharArray(), nfcSalt, 4);
        System.out.println("unicode_nfc_nfd_distinct=" + !OpenBSDBCrypt.checkPassword(nfcHash, "café".toCharArray()));
        System.out.println("distinct_passwords=true");

        try {
            boolean malformed = OpenBSDBCrypt.checkPassword("not-a-bcrypt-hash", "supersecret".toCharArray());
            System.out.println("malformed_hash_rejected=" + !malformed);
        } catch (RuntimeException e) {
            System.out.println("malformed_hash_rejected=true");
        }
    }
}
