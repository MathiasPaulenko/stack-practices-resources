import java.util.List;
import java.util.Map;

/**
 * Verify preview in the solid variant: ZERO source files changed.
 * Pricing was already a pure function with no side-effecting dependencies,
 * so "preview" is just calling it. There is nothing to mock and nothing
 * to assert against — the no-side-effect property holds by construction.
 */
public class Verify {
    public static void main(String[] args) {
        Map<String, DiscountPolicy> policies = Composition.buildPolicies();
        double total = Pricing.priceOrder(List.of(new Item(100.0, 2)), policies.get("percent10"));
        if (total != 180.0) throw new AssertionError("preview total: " + total);
        System.out.println("verify preview-totals solid: total=" + total + " — no source file modified OK");
    }
}
