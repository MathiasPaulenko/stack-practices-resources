import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

/**
 * Order aggregate: the consistency boundary of the sales context.
 * Same invariants as the Python and JavaScript versions, so the
 * mutation-testing argument in the guide transfers across stacks.
 *
 * Single file on purpose: javac OrderAggregate.java compiles everything.
 */
public class OrderAggregate {

    public static class DomainException extends RuntimeException {
        public DomainException(String message) { super(message); }
    }

    public static class InvalidOperation extends DomainException {
        public InvalidOperation(String message) { super(message); }
    }

    public static class CurrencyMismatch extends DomainException {
        public CurrencyMismatch(String message) { super(message); }
    }

    public enum OrderStatus { PENDING, CONFIRMED, CANCELLED }

    /** Value object: immutable, no identity, compared by value. */
    public static final class Money {
        private final BigDecimal amount;
        private final String currency;

        public Money(BigDecimal amount, String currency) {
            this.amount = amount;
            this.currency = currency;
        }

        public BigDecimal amount() { return amount; }
        public String currency() { return currency; }

        public Money add(Money other) {
            if (!this.currency.equals(other.currency)) {
                throw new CurrencyMismatch(
                    "Cannot add " + other.currency + " to " + this.currency);
            }
            return new Money(this.amount.add(other.amount), this.currency);
        }

        public Money multiply(int factor) {
            return new Money(this.amount.multiply(BigDecimal.valueOf(factor)), this.currency);
        }

        @Override
        public boolean equals(Object o) {
            if (!(o instanceof Money other)) return false;
            return amount.compareTo(other.amount) == 0 && currency.equals(other.currency);
        }

        @Override
        public int hashCode() {
            return 31 * amount.stripTrailingZeros().hashCode() + currency.hashCode();
        }
    }

    public static final class OrderLine {
        private final String productId;
        private final int quantity;
        private final Money unitPrice;

        public OrderLine(String productId, int quantity, Money unitPrice) {
            this.productId = productId;
            this.quantity = quantity;
            this.unitPrice = unitPrice;
        }

        public Money total() { return unitPrice.multiply(quantity); }
    }

    /** Domain event: something meaningful that already happened. */
    public static final class OrderConfirmed {
        public final String orderId;
        public final String customerId;
        public final Money total;
        public final Instant confirmedAt;

        public OrderConfirmed(String orderId, String customerId, Money total) {
            this.orderId = orderId;
            this.customerId = customerId;
            this.total = total;
            this.confirmedAt = Instant.now();
        }
    }

    public static final int MAX_LINES_PER_ORDER = 50;

    /** Aggregate root. All modifications go through these methods. */
    public static class Order {
        private final String orderId;
        private final String customerId;
        private final List<OrderLine> lines = new ArrayList<>();
        private OrderStatus status = OrderStatus.PENDING;
        private List<Object> events = new ArrayList<>();

        public Order(String orderId, String customerId) {
            this.orderId = orderId;
            this.customerId = customerId;
        }

        public OrderStatus status() { return status; }

        public List<OrderLine> lines() { return Collections.unmodifiableList(lines); }

        public void addLine(String productId, int quantity, Money unitPrice) {
            if (status != OrderStatus.PENDING) {
                throw new InvalidOperation("Cannot modify a confirmed order");
            }
            if (lines.size() >= MAX_LINES_PER_ORDER) {
                throw new DomainException("Max " + MAX_LINES_PER_ORDER + " lines per order");
            }
            if (quantity <= 0) {
                throw new DomainException("Quantity must be positive");
            }
            if (!lines.isEmpty() && !unitPrice.currency().equals(lines.get(0).unitPrice.currency())) {
                throw new CurrencyMismatch("All lines of an order share one currency");
            }
            lines.add(new OrderLine(productId, quantity, unitPrice));
        }

        public Money total() {
            if (lines.isEmpty()) {
                return new Money(BigDecimal.ZERO, "USD");
            }
            Money result = lines.get(0).total();
            for (int i = 1; i < lines.size(); i++) {
                result = result.add(lines.get(i).total());
            }
            return result;
        }

        public void confirm() {
            if (lines.isEmpty()) {
                throw new DomainException("Cannot confirm an empty order");
            }
            if (total().amount().compareTo(BigDecimal.ZERO) <= 0) {
                throw new DomainException("Total must be positive");
            }
            status = OrderStatus.CONFIRMED;
            events.add(new OrderConfirmed(orderId, customerId, total()));
        }

        public void cancel() {
            if (status == OrderStatus.CONFIRMED) {
                throw new InvalidOperation("Cannot cancel a confirmed order");
            }
            status = OrderStatus.CANCELLED;
        }

        /** Drain pending domain events exactly once. */
        public List<Object> pullEvents() {
            List<Object> drained = events;
            events = new ArrayList<>();
            return drained;
        }
    }
}
