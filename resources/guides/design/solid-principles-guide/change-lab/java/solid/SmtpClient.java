import java.util.ArrayList;
import java.util.List;

/**
 * Low-level email transport. In production this talks to an SMTP server;
 * here it records sends so the lab can observe and count them.
 */
public class SmtpClient {
    public final List<String> sent = new ArrayList<>();

    public void send(String to, String subject) {
        sent.add(to + "|" + subject);
        System.out.println("SMTP -> " + to + ": " + subject);
    }
}
