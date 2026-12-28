import java.util.List;

/**
 * Coupled baseline + preview: a dryRun flag threaded through the method
 * that still owns pricing, persistence and notification.
 */
public class CheckoutService {
    private final SmtpClient smtp = new SmtpClient();
    private final OrderDatabase db = new OrderDatabase();

    public double checkout(Customer customer, List<Item> items) {
        return checkout(customer, items, false);
    }

    public double checkout(Customer customer, List<Item> items, boolean dryRun) {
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
        if (!dryRun) {
            db.insert(customer.name() + "|" + total);
            smtp.send(customer.email(), "Order confirmed: " + total);
        }
        return total;
    }

    public double preview(Customer customer, List<Item> items) {
        return checkout(customer, items, true);
    }

    static double round2(double value) {
        return Math.round(value * 100.0) / 100.0;
    }
}
