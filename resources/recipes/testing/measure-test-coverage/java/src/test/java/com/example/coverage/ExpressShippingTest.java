package com.example.coverage;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class ExpressShippingTest {
    @Test
    void expressSmallOrderPaysExpressRate() {
        assertEquals(12.0, Shipping.shippingCost(20, true));
    }

    @Test
    void negativeTotalIsRejected() {
        assertThrows(IllegalArgumentException.class, () -> Shipping.shippingCost(-1, false));
    }
}
