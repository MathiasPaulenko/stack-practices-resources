/**
 * New channel = new adapters of the existing port, plus a dispatcher
 * that picks the channel per customer. Checkout never learns about SMS.
 */
public class ChannelNotifier implements Notifier {
    private final SmtpClient smtp;
    private final SmsGateway sms;

    public ChannelNotifier(SmtpClient smtp, SmsGateway sms) {
        this.smtp = smtp;
        this.sms = sms;
    }

    @Override
    public void sendConfirmation(Customer customer, double total) {
        if (customer.email() != null) {
            smtp.send(customer.email(), "Order confirmed: " + total);
        } else {
            sms.send(customer.phone(), "Order confirmed: " + total);
        }
    }
}
