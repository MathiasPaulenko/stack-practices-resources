from prometheus_client import Histogram

DB_QUERY_DURATION = Histogram(
    "db_query_duration_seconds",
    "Database query duration",
    ["operation"],
)


@DB_QUERY_DURATION.labels(operation="find_users").time()
def find_users():
    return db.execute("SELECT * FROM users")


def find_orders():
    with DB_QUERY_DURATION.labels(operation="find_orders").time():
        return db.execute("SELECT * FROM orders")
