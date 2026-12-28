public class FlatOffAbove implements DiscountPolicy {
    private final double threshold;
    private final double amount;

    public FlatOffAbove(double threshold, double amount) {
        this.threshold = threshold;
        this.amount = amount;
    }

    @Override
    public double apply(double subtotal) {
        if (subtotal >= threshold) {
            return DiscountPolicy.round2(subtotal - amount);
        }
        return DiscountPolicy.round2(subtotal);
    }
}
