import java.util.List;
import java.util.Map;

/** Pricing is a pure function of items plus a discount policy. */
public final class Pricing {
    private Pricing() {
    }

    public static double subtotalOf(List<Item> items) {
        return items.stream().mapToDouble(i -> i.price() * i.qty()).sum();
    }

    public static double priceOrder(List<Item> items, DiscountPolicy policy) {
        return policy.apply(subtotalOf(items));
    }

    public static DiscountPolicy policyFor(Map<String, DiscountPolicy> policies, String coupon) {
        return policies.getOrDefault(coupon == null ? "" : coupon, new NoDiscount());
    }
}
