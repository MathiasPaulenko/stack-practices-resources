public class SqlOrderRepository implements OrderRepository {
    private final OrderDatabase db;

    public SqlOrderRepository(OrderDatabase db) {
        this.db = db;
    }

    @Override
    public void save(String order) {
        db.insert(order);
    }
}
