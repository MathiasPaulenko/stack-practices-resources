package cleanapp.infra;

import cleanapp.ports.Notifier;

/** Infrastructure adapts the port, and points upward — never the reverse. */
public class SmtpNotifier implements Notifier {
    @Override
    public void sendConfirmation(String to, double total) {
        System.out.println("SMTP -> " + to + ": Order confirmed: " + total);
    }
}
