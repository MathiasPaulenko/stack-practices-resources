import java.io.FileInputStream;
import java.util.HexFormat;
import java.util.Properties;

import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.PBEKeySpec;

import org.bouncycastle.crypto.generators.OpenBSDBCrypt;
import org.bouncycastle.crypto.params.Argon2Parameters;

public class VerifyVectors {
    public static void main(String[] args) throws Exception {
        Properties vectors = new Properties();
        try (FileInputStream input = new FileInputStream("vectors.properties")) {
            vectors.load(input);
        }
        String password = vectors.getProperty("password");

        byte[] c1 = pbkdf2("password", "salt".getBytes(), 1, 160, "PBKDF2WithHmacSHA1");
        byte[] c2 = pbkdf2("password", "salt".getBytes(), 2, 160, "PBKDF2WithHmacSHA1");
        byte[] sha256 = pbkdf2(
                password,
                HexFormat.of().parseHex(vectors.getProperty("pbkdf2.sha256.salt.hex")),
                Integer.parseInt(vectors.getProperty("pbkdf2.sha256.iterations")),
                256,
                "PBKDF2WithHmacSHA256");

        boolean bcryptOk = OpenBSDBCrypt.checkPassword(
                vectors.getProperty("bcrypt.fixture"), password.toCharArray());
        boolean argon2Ok = HashArgon2.verifyPassword(password, vectors.getProperty("argon2id.fixture"));

        System.out.println("pbkdf2_rfc6070_c1=" + pass(HexFormat.of().formatHex(c1).equals(vectors.getProperty("pbkdf2.rfc6070.c1.sha1"))));
        System.out.println("pbkdf2_rfc6070_c2=" + pass(HexFormat.of().formatHex(c2).equals(vectors.getProperty("pbkdf2.rfc6070.c2.sha1"))));
        System.out.println("pbkdf2_sha256_vector=" + pass(HexFormat.of().formatHex(sha256).equals(vectors.getProperty("pbkdf2.sha256.key.hex"))));
        System.out.println("bcrypt_fixture_verify=" + pass(bcryptOk));
        System.out.println("argon2id_fixture_verify=" + pass(argon2Ok));
        int defaultType = new Argon2Parameters.Builder().build().getType();
        System.out.println("bouncycastle_default_builder_type=" + (defaultType == Argon2Parameters.ARGON2_i ? "argon2i" : "other"));
    }

    private static byte[] pbkdf2(String password, byte[] salt, int iterations, int bits, String algorithm) throws Exception {
        PBEKeySpec spec = new PBEKeySpec(password.toCharArray(), salt, iterations, bits);
        return SecretKeyFactory.getInstance(algorithm).generateSecret(spec).getEncoded();
    }

    private static String pass(boolean value) {
        return value ? "pass" : "fail";
    }
}
