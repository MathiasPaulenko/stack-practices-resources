/** The notifier port: what checkout needs, not how any channel works. */
public interface Notifier {
    void sendConfirmation(Customer customer, double total);
}
