import java.util.HashMap;
import java.util.Map;

/**
 * LSP violation: a read-only replica exposed behind the same abstraction.
 * It compiles cleanly, passes instanceof checks — and breaks the parent
 * contract the first time a caller saves through it.
 */
public class ReadOnlyReplicaRepository implements OrderRepository {
    private final Map<Integer, Order> store = new HashMap<>();

    @Override
    public void save(Order order) {
        throw new IllegalStateException("replica is read-only");
    }

    @Override
    public Order get(int id) {
        return store.get(id);
    }
}
