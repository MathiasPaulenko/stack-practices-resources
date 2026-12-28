/** The repository port: checkout knows orders are stored, not where. */
public interface OrderRepository {
    void save(String order);
}
