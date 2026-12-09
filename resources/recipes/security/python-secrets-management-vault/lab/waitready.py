import time
import hvac
import psycopg2

def wait_vault(addr: str, timeout: float = 30.0) -> hvac.Client:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            client = hvac.Client(url=addr)
            health = client.sys.read_health_status(method="GET")
            if isinstance(health, dict) and not health.get("sealed", True):
                return client
        except Exception:
            pass
        time.sleep(0.5)
    raise TimeoutError("vault not ready")

def wait_postgres(timeout: float = 30.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            psycopg2.connect(dbname="appdb", connect_timeout=2).close()
            return
        except psycopg2.OperationalError:
            time.sleep(0.5)
    raise TimeoutError("postgres not ready")
