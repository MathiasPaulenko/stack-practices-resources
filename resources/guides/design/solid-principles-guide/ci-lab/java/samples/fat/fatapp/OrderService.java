package fatapp;

import java.util.ArrayList;
import java.util.List;

/**
 * Blatant SRP and OCP violations: one class validates, prices with an
 * if/else chain that grows per release, notifies, persists and reports.
 * No static dependency rule will ever fire here — there is nothing
 * cross-package about being a mess.
 */
public class OrderService {
    private final List<String> orders = new ArrayList<>();

    public double checkout(String email, String coupon, double subtotal) {
        if (email == null) {
            throw new IllegalArgumentException("email required");
        }
        double total;
        if ("percent10".equals(coupon)) {
            total = subtotal * 0.9;
        } else if ("flat200".equals(coupon)) {
            total = subtotal - 200;
        } else if ("vip15".equals(coupon)) {
            total = subtotal * 0.85;
        } else {
            total = subtotal;
        }
        orders.add(email + "|" + total);
        System.out.println("SMTP -> " + email + ": Order confirmed");
        System.out.println("INSERT INTO orders ... " + total);
        return total;
    }
}
