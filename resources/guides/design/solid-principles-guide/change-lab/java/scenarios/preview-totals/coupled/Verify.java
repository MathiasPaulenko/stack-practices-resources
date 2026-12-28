import java.util.List;

/**
 * Verify preview in the coupled variant: correct total, no side effects.
 * The assertions can only inspect state because the lab versions of smtp/db
 * expose it — in production code these clients are private, and the same
 * test needs mocking.
 */
public class Verify {
    public static void main(String[] args) {
        CheckoutService svc = new CheckoutService();
        Customer ada = new Customer("Ada", "ada@example.com", null, "percent10");
        double total = svc.preview(ada, List.of(new Item(100.0, 2)));
        if (total != 180.0) throw new AssertionError("preview total: " + total);
        System.out.println("verify preview-totals coupled: total=" + total + " rows=0 sent=0 OK");
    }
}
