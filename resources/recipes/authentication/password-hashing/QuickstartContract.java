public class QuickstartContract {
    public static void main(String[] args) throws Exception {
        String password = "supersecret";

        String bcryptFirst = Quickstart.bcryptHash(password);
        String bcryptSecond = Quickstart.bcryptHash(password);
        print("bcrypt_fresh", !bcryptFirst.equals(bcryptSecond));
        print("bcrypt_correct", Quickstart.bcryptVerify(password, bcryptFirst));
        print("bcrypt_wrong", !Quickstart.bcryptVerify("wrong-password", bcryptFirst));
        print("bcrypt_malformed", !Quickstart.bcryptVerify(password, "not-a-hash"));

        String argon2First = Quickstart.argon2Hash(password);
        String argon2Second = Quickstart.argon2Hash(password);
        print("argon2_fresh", !argon2First.equals(argon2Second));
        print("argon2_correct", Quickstart.argon2Verify(password, argon2First));
        print("argon2_wrong", !Quickstart.argon2Verify("wrong-password", argon2First));
        print("argon2_malformed", !Quickstart.argon2Verify(password, "not-a-hash"));

        String pbkdf2First = Quickstart.pbkdf2Hash(password);
        String pbkdf2Second = Quickstart.pbkdf2Hash(password);
        print("pbkdf2_fresh", !pbkdf2First.equals(pbkdf2Second));
        print("pbkdf2_correct", Quickstart.pbkdf2Verify(password, pbkdf2First));
        print("pbkdf2_wrong", !Quickstart.pbkdf2Verify("wrong-password", pbkdf2First));
        print("pbkdf2_malformed", !Quickstart.pbkdf2Verify(password, "not-a-hash"));
    }

    private static void print(String key, boolean value) {
        System.out.println(key + "=" + value);
    }
}
