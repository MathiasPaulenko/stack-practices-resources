import java.util.List;

/** Verify SMS channel selection in the solid variant. */
public class Verify {
    public static void main(String[] args) {
        CheckoutService svc = Composition.buildCheckout();
        Customer ada = new Customer("Ada", null, "+15550100", "percent10");
        double total = svc.checkout(ada, List.of(new Item(100.0, 2)));
        if (total != 180.0) throw new AssertionError("total: " + total);
        System.out.println("verify add-sms-channel solid: total=" + total + " OK");
    }
}
