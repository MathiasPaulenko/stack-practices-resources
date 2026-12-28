public class PercentOff implements DiscountPolicy {
    private final double percent;

    public PercentOff(double percent) {
        this.percent = percent;
    }

    @Override
    public double apply(double subtotal) {
        return DiscountPolicy.round2(subtotal * (1 - percent / 100));
    }
}
