import java.util.ArrayList;
import java.util.List;

/** Low-level SMS transport, shared by both variants. */
public class SmsGateway {
    public final List<String> sent = new ArrayList<>();

    public void send(String to, String message) {
        sent.add(to + "|" + message);
        System.out.println("SMS -> " + to + ": " + message);
    }
}
