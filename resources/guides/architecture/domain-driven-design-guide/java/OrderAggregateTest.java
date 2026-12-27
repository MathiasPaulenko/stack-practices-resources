import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;


/**
 * Same invariant tests as the Python and JavaScript suites.
 * Behavior is exercised through the aggregate root's public methods.
 *
 * Run with the JUnit console launcher (see README.md).
 */
class OrderAggregateTest {

    private static OrderAggregate.Money usd(String amount) {
        return new OrderAggregate.Money(new BigDecimal(amount), "USD");
    }

    private static OrderAggregate.Order pendingOrder() {
        OrderAggregate.Order order = new OrderAggregate.Order("order-1", "customer-1");
        order.addLine("prod-1", 2, usd("10"));
        return order;
    }

    // --- invariant: a confirmed order is closed for modification ---

    @Test
    void cannotAddLineToConfirmedOrder() {
        OrderAggregate.Order order = pendingOrder();
        order.confirm();
        assertThrows(OrderAggregate.InvalidOperation.class,
            () -> order.addLine("prod-2", 1, usd("5")));
    }

    @Test
    void cannotCancelConfirmedOrder() {
        OrderAggregate.Order order = pendingOrder();
        order.confirm();
        assertThrows(OrderAggregate.InvalidOperation.class, order::cancel);
    }

    @Test
    void canCancelPendingOrder() {
        OrderAggregate.Order order = pendingOrder();
        order.cancel();
        assertEquals(OrderAggregate.OrderStatus.CANCELLED, order.status());
    }

    // --- invariant: an order needs lines to confirm ---

    @Test
    void cannotConfirmEmptyOrder() {
        OrderAggregate.Order order = new OrderAggregate.Order("order-1", "customer-1");
        assertThrows(OrderAggregate.DomainException.class, order::confirm);
    }

    @Test
    void confirmEmptyOrderPublishesNoEvent() {
        OrderAggregate.Order order = new OrderAggregate.Order("order-1", "customer-1");
        assertThrows(OrderAggregate.DomainException.class, order::confirm);
        assertTrue(order.pullEvents().isEmpty());
    }

    // --- invariant: line count is bounded ---

    @Test
    void maxLinesPerOrderEnforced() {
        OrderAggregate.Order order = new OrderAggregate.Order("order-1", "customer-1");
        for (int i = 0; i < OrderAggregate.MAX_LINES_PER_ORDER; i++) {
            order.addLine("prod-" + i, 1, usd("1"));
        }
        assertThrows(OrderAggregate.DomainException.class,
            () -> order.addLine("prod-overflow", 1, usd("1")));
    }

    // --- invariant: quantity is positive ---

    @Test
    void zeroQuantityRejected() {
        OrderAggregate.Order order = new OrderAggregate.Order("order-1", "customer-1");
        assertThrows(OrderAggregate.DomainException.class,
            () -> order.addLine("prod-1", 0, usd("10")));
    }

    @Test
    void negativeQuantityRejected() {
        OrderAggregate.Order order = new OrderAggregate.Order("order-1", "customer-1");
        assertThrows(OrderAggregate.DomainException.class,
            () -> order.addLine("prod-1", -3, usd("10")));
    }

    // --- invariant: one currency per order ---

    @Test
    void mixedCurrencyLinesRejected() {
        OrderAggregate.Order order = new OrderAggregate.Order("order-1", "customer-1");
        order.addLine("prod-1", 1, usd("10"));
        assertThrows(OrderAggregate.CurrencyMismatch.class,
            () -> order.addLine("prod-2", 1, new OrderAggregate.Money(new BigDecimal("10"), "EUR")));
    }

    @Test
    void moneyAddAcrossCurrenciesRejected() {
        assertThrows(OrderAggregate.CurrencyMismatch.class,
            () -> usd("10").add(new OrderAggregate.Money(new BigDecimal("5"), "EUR")));
    }

    // --- value objects compare by value ---

    @Test
    void moneyEqualityByValue() {
        assertEquals(usd("10"), usd("10"));
        assertTrue(!usd("10").equals(usd("5")));
        assertTrue(!usd("10").equals(new OrderAggregate.Money(new BigDecimal("10"), "EUR")));
    }

    // --- the aggregate publishes what happened, exactly once ---

    @Test
    void confirmPublishesOrderConfirmedWithTotal() {
        OrderAggregate.Order order = pendingOrder();
        order.addLine("prod-2", 1, usd("30"));
        order.confirm();
        var events = order.pullEvents();
        assertEquals(1, events.size());
        assertInstanceOf(OrderAggregate.OrderConfirmed.class, events.get(0));
        assertEquals(usd("50"), ((OrderAggregate.OrderConfirmed) events.get(0)).total);
    }

    @Test
    void pullEventsDrainsExactlyOnce() {
        OrderAggregate.Order order = pendingOrder();
        order.confirm();
        var first = order.pullEvents();
        var second = order.pullEvents();
        assertEquals(1, first.size());
        assertTrue(second.isEmpty());
    }

    // --- the total is derived, never stored ---

    @Test
    void totalReflectsLinesAndQuantities() {
        OrderAggregate.Order order = new OrderAggregate.Order("order-1", "customer-1");
        order.addLine("prod-1", 2, usd("10"));
        order.addLine("prod-2", 3, usd("5"));
        assertEquals(usd("35"), order.total());
    }

    @Test
    void emptyOrderTotalIsZero() {
        OrderAggregate.Order order = new OrderAggregate.Order("order-1", "customer-1");
        assertEquals(0, order.total().amount().compareTo(BigDecimal.ZERO));
    }
}
