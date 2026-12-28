/** SMS adapter of the existing notifier port. */
public class SmsNotifier implements Notifier {
    private final SmsGateway sms;

    public SmsNotifier(SmsGateway sms) {
        this.sms = sms;
    }

    @Override
    public void sendConfirmation(Customer customer, double total) {
        sms.send(customer.phone(), "Order confirmed: " + total);
    }
}
