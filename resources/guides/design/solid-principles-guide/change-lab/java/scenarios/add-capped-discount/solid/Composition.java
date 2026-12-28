import java.util.HashMap;
import java.util.Map;

/** Composition root: the one place that knows which implementations exist. */
public final class Composition {
    private Composition() {
    }

    public static Map<String, DiscountPolicy> buildPolicies() {
        Map<String, DiscountPolicy> policies = new HashMap<>();
        policies.put("percent10", new PercentOff(10));
        policies.put("flat200", new FlatOffAbove(1000, 200));
        policies.put("vip15", new CappedPercentOff(15, 250));
        return policies;
    }

    public static CheckoutService buildCheckout() {
        return new CheckoutService(
                buildPolicies(),
                new EmailNotifier(new SmtpClient()),
                new SqlOrderRepository(new OrderDatabase()));
    }
}
