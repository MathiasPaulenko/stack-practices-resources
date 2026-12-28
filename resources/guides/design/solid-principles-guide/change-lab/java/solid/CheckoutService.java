import java.util.List;
import java.util.Map;

/**
 * Checkout orchestrates ports. It contains no pricing, transport
 * or persistence decisions, so those changes never land here.
 */
public class CheckoutService {
    private final Map<String, DiscountPolicy> policies;
    private final Notifier notifier;
    private final OrderRepository repository;

    public CheckoutService(Map<String, DiscountPolicy> policies, Notifier notifier, OrderRepository repository) {
        this.policies = policies;
        this.notifier = notifier;
        this.repository = repository;
    }

    public double checkout(Customer customer, List<Item> items) {
        DiscountPolicy policy = Pricing.policyFor(policies, customer.coupon());
        double total = Pricing.priceOrder(items, policy);
        repository.save(customer.name() + "|" + total);
        notifier.sendConfirmation(customer, total);
        return total;
    }
}
