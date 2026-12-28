/** New discount rules are new classes, never edits to existing ones. */
public interface DiscountPolicy {
    double apply(double subtotal);

    static double round2(double value) {
        return Math.round(value * 100.0) / 100.0;
    }
}
