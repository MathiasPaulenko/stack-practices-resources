import java.util.concurrent.locks.ReentrantLock;

public class LockOrderingExample {
    private static final class Account {
        private final long id;
        private final ReentrantLock lock = new ReentrantLock();
        private long balance;

        Account(long id, long balance) {
            this.id = id;
            this.balance = balance;
        }
    }

    public static void transfer(Account from, Account to, long amount) {
        Account first = from.id < to.id ? from : to;
        Account second = from.id < to.id ? to : from;

        first.lock.lock();
        try {
            second.lock.lock();
            try {
                if (from.balance < amount) {
                    throw new IllegalArgumentException("insufficient funds");
                }
                from.balance -= amount;
                to.balance += amount;
            } finally {
                second.lock.unlock();
            }
        } finally {
            first.lock.unlock();
        }
    }

    public static void main(String[] args) {
        Account a = new Account(1, 1_000);
        Account b = new Account(2, 500);
        transfer(a, b, 100);
        transfer(b, a, 50);
        System.out.println("transfers completed in a stable lock order");
    }
}
