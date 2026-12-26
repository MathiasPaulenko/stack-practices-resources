package com.example.coverage;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class StandardShippingTest {
    @Test
    void standardSmallOrderPaysFlatRate() {
        assertEquals(5.0, Shipping.shippingCost(20, false));
    }

    @Test
    void standardLargeOrderIsFree() {
        assertEquals(0.0, Shipping.shippingCost(80, false));
    }
}
