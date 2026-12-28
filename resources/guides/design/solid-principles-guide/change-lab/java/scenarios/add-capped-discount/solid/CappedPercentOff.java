/**
 * The new discount rule is a new class in a new file.
 * Nothing that already worked gets edited.
 */
public class CappedPercentOff implements DiscountPolicy {
    private final double percent;
    private final double cap;

    public CappedPercentOff(double percent, double cap) {
        this.percent = percent;
        this.cap = cap;
    }

    @Override
    public double apply(double subtotal) {
        double discount = Math.min(subtotal * percent / 100, cap);
        return DiscountPolicy.round2(subtotal - discount);
    }
}
