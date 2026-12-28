import java.util.List;

/**
 * Verify the vip15 capped-percent coupon in the solid variant.
 * The new policy is also tested in isolation, with no service at all.
 */
public class Verify {
    public static void main(String[] args) {
        CappedPercentOff policy = new CappedPercentOff(15, 250);
        if (policy.apply(2000.0) != 1750.0) throw new AssertionError("cap");
        if (policy.apply(200.0) != 170.0) throw new AssertionError("no cap");

        CheckoutService svc = Composition.buildCheckout();
        Customer ada = new Customer("Ada", "ada@example.com", null, "vip15");
        double total = svc.checkout(ada, List.of(new Item(1000.0, 2)));
        if (total != 1750.0) throw new AssertionError("cap should apply: " + total);
        System.out.println("verify add-capped-discount solid: isolated+wired total=" + total + " OK");
    }
}
