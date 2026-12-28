import java.util.List;

/** Verify the vip15 capped-percent coupon in the coupled variant. */
public class Verify {
    public static void main(String[] args) {
        CheckoutService svc = new CheckoutService();
        Customer ada = new Customer("Ada", "ada@example.com", null, "vip15");
        Customer bo = new Customer("Bo", "bo@example.com", null, "vip15");
        double big = svc.checkout(ada, List.of(new Item(1000.0, 2)));
        double small = svc.checkout(bo, List.of(new Item(100.0, 2)));
        if (big != 1750.0) throw new AssertionError("cap should apply: " + big);
        if (small != 170.0) throw new AssertionError("no cap below threshold: " + small);
        System.out.println("verify add-capped-discount coupled: big=" + big + " small=" + small + " OK");
    }
}
