public class EmailNotifier implements Notifier {
    private final SmtpClient smtp;

    public EmailNotifier(SmtpClient smtp) {
        this.smtp = smtp;
    }

    @Override
    public void sendConfirmation(Customer customer, double total) {
        smtp.send(customer.email(), "Order confirmed: " + total);
    }
}
