import java.util.List;

/**
 * Coupled baseline + capped-percent coupon: the new rule lands inside
 * the same method that persists and notifies.
 */
public class CheckoutService {
    private final SmtpClient smtp = new SmtpClient();
    private final OrderDatabase db = new OrderDatabase();

    public double checkout(Customer customer, List<Item> items) {
        double subtotal = items.stream().mapToDouble(i -> i.price() * i.qty()).sum();
        String coupon = customer.coupon();
        double total;
        if ("percent10".equals(coupon)) {
            total = round2(subtotal * 0.9);
        } else if ("flat200".equals(coupon) && subtotal >= 1000) {
            total = round2(subtotal - 200);
        } else if ("vip15".equals(coupon) && subtotal * 0.15 > 250) {
            total = round2(subtotal - 250);
        } else if ("vip15".equals(coupon)) {
            total = round2(subtotal * 0.85);
        } else {
            total = round2(subtotal);
        }
        db.insert(customer.name() + "|" + total);
        smtp.send(customer.email(), "Order confirmed: " + total);
        return total;
    }

    static double round2(double value) {
        return Math.round(value * 100.0) / 100.0;
    }
}
