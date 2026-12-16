# Order pricing test list

Initial list, written before the first implementation cycle:

- [x] An empty order totals zero cents.
- [x] Line item totals are unit price times quantity.
- [x] Negative prices or quantities are rejected.
- [x] `SAVE10` takes ten percent off the subtotal.
- [x] Unknown discount codes do not change the total.
- [x] `SAVE20CAPPED` cannot discount more than 2,500 cents.
- [x] Tax is rounded half-up to whole cents.
- [x] Tax is calculated after the discount, not before it.

Added while the cycles exposed edge cases:

- [x] Percentage discounts also round half-up to whole cents.
- [x] Negative tax rates are rejected.

This file is part of the evidence: the first eight entries were the starting list; the last two were added when the red bar exposed rounding and validation gaps.
