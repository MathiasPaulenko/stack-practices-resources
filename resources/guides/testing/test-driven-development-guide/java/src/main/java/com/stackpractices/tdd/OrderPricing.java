package com.stackpractices.tdd;

import java.util.List;
import java.util.Map;

public final class OrderPricing {
    private static final Map<String, Discount> DISCOUNTS = Map.of(
        "SAVE10", new Discount(10, null),
        "SAVE20CAPPED", new Discount(20, 2500)
    );

    public int totalCents(List<LineItem> items, String discountCode, int taxBasisPoints) {
        if (taxBasisPoints < 0) {
            throw new IllegalArgumentException("tax rate cannot be negative");
        }

        for (LineItem item : items) {
            if (item.unitPriceCents() < 0 || item.quantity() < 0) {
                throw new IllegalArgumentException("line item amounts cannot be negative");
            }
        }

        int subtotal = items.stream()
            .mapToInt(item -> item.unitPriceCents() * item.quantity())
            .sum();
        int discount = discountCents(subtotal, discountCode);
        int taxable = Math.max(0, subtotal - discount);
        int tax = (taxable * taxBasisPoints + 5000) / 10000;
        return taxable + tax;
    }

    private int discountCents(int subtotal, String discountCode) {
        if (discountCode == null) {
            return 0;
        }

        Discount discount = DISCOUNTS.get(discountCode);
        if (discount == null) {
            return 0;
        }

        int amount = (subtotal * discount.percent() + 50) / 100;
        if (discount.capCents() != null) {
            return Math.min(amount, discount.capCents());
        }
        return amount;
    }

    private record Discount(int percent, Integer capCents) {
    }
}
