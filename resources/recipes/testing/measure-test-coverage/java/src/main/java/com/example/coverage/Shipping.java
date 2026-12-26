package com.example.coverage;

public final class Shipping {
    private Shipping() {
    }

    public static double shippingCost(double total, boolean express) {
        if (total < 0) {
            throw new IllegalArgumentException("total must be positive");
        }
        if (express) {
            if (total >= 100) {
                return 0.0;
            }
            return 12.0;
        }
        if (total >= 50) {
            return 0.0;
        }
        return 5.0;
    }
}
