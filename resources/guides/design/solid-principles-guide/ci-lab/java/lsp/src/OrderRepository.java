/** The repository contract every implementation must honor:
 * after save(order), get(order.id) returns that same order. */
public interface OrderRepository {
    void save(Order order);
    Order get(int id);
}
