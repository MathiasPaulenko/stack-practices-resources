package violatingapp.infra;

/** Concrete low-level transport. */
public class Smtp {
    public static void sendEmail(String to, String subject) {
        System.out.println("SMTP -> " + to + ": " + subject);
    }
}
