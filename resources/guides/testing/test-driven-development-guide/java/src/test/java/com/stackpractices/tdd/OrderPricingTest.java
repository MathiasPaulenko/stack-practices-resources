package com.stackpractices.tdd;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import org.junit.jupiter.api.Test;

class OrderPricingTest {
    private final OrderPricing pricing = new OrderPricing();

    @Test
    void totalsZeroForAnEmptyOrder() {
        assertEquals(0, pricing.totalCents(List.of(), null, 0));
    }

    @Test
    void sumsLineItemTotals() {
        List<LineItem> items = List.of(
            new LineItem(1000, 2),
            new LineItem(250, 1)
        );

        assertEquals(2250, pricing.totalCents(items, null, 0));
    }

    @Test
    void rejectsNegativeAmounts() {
        assertThrows(IllegalArgumentException.class,
            () -> pricing.totalCents(List.of(new LineItem(-1, 1)), null, 0));
        assertThrows(IllegalArgumentException.class,
            () -> pricing.totalCents(List.of(new LineItem(100, -1)), null, 0));
    }

    @Test
    void appliesSave10Discount() {
        assertEquals(1800, pricing.totalCents(List.of(new LineItem(2000, 1)), "SAVE10", 0));
    }

    @Test
    void roundsDiscountsHalfUpToCents() {
        assertEquals(899, pricing.totalCents(List.of(new LineItem(999, 1)), "SAVE10", 0));
    }

    @Test
    void ignoresUnknownDiscountCodes() {
        assertEquals(2000, pricing.totalCents(List.of(new LineItem(2000, 1)), "NOPE", 0));
    }

    @Test
    void capsLargeDiscounts() {
        assertEquals(17500, pricing.totalCents(List.of(new LineItem(20000, 1)), "SAVE20CAPPED", 0));
    }

    @Test
    void roundsTaxHalfUpToCents() {
        assertEquals(101, pricing.totalCents(List.of(new LineItem(100, 1)), null, 50));
    }

    @Test
    void calculatesTaxAfterDiscount() {
        assertEquals(1980, pricing.totalCents(List.of(new LineItem(2000, 1)), "SAVE10", 1000));
    }

    @Test
    void rejectsNegativeTaxRates() {
        assertThrows(IllegalArgumentException.class,
            () -> pricing.totalCents(List.of(new LineItem(100, 1)), null, -1));
    }
}
