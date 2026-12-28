package cleanapp.ports;

/** The port lives on the domain side: checkout states what it needs. */
public interface Notifier {
    void sendConfirmation(String to, double total);
}
