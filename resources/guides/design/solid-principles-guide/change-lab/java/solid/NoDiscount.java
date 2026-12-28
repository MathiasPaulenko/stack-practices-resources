public class NoDiscount implements DiscountPolicy {
    @Override
    public double apply(double subtotal) {
        return DiscountPolicy.round2(subtotal);
    }
}
