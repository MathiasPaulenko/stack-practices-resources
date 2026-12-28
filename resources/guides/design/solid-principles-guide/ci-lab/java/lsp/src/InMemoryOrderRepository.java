import java.util.HashMap;
import java.util.Map;

/** Compliant implementation: what you save is what you get. */
public class InMemoryOrderRepository implements OrderRepository {
    private final Map<Integer, Order> store = new HashMap<>();

    @Override
    public void save(Order order) {
        store.put(order.id(), order);
    }

    @Override
    public Order get(int id) {
        return store.get(id);
    }
}
