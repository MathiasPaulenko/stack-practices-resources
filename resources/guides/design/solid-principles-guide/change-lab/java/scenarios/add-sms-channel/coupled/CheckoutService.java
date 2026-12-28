import java.util.List;

/**
 * Coupled baseline + SMS: channel selection and a second transport
 * both land inside the service that already owned everything else.
 */
public class CheckoutService {
    private final SmtpClient smtp = new SmtpClient();
    private final SmsGateway sms = new SmsGateway();
    private final OrderDatabase db = new OrderDatabase();

    public double checkout(Customer customer, List<Item> items) {
        double subtotal = items.stream().mapToDouble(i -> i.price() * i.qty()).sum();
        String coupon = customer.coupon();
        double total;
        if ("percent10".equals(coupon)) {
            total = round2(subtotal * 0.9);
        } else if ("flat200".equals(coupon) && subtotal >= 1000) {
            total = round2(subtotal - 200);
        } else {
            total = round2(subtotal);
        }
        db.insert(customer.name() + "|" + total);
        if (customer.email() != null) {
            smtp.send(customer.email(), "Order confirmed: " + total);
        } else {
            sms.send(customer.phone(), "Order confirmed: " + total);
        }
        return total;
    }

    static double round2(double value) {
        return Math.round(value * 100.0) / 100.0;
    }
}
