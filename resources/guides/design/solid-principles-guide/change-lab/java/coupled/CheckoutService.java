import java.util.List;

/**
 * Coupled baseline: one service computes prices, notifies and persists.
 * Every change axis lands in this file.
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
