# Mutation matrix

Measured 2026-12-29 over 240 corpus cases.

| Mutation/control | Raw changed | Scrubbed changed | Business changed | Meaning |
|---|---:|---:|---:|---|
| baseline-no-mutation | 0.0% | 0.0% | 0.0% | Unmodified implementation with the same injected metadata. |
| uncontrolled-metadata-no-mutation | 100.0% | 0.0% | 0.0% | Unmodified implementation, but trace_id and generated_at differ between capture and verification. |
| rounding-half-even | 4.17% | 4.17% | 4.17% | Changes half-cent rounding from half-up to Python's half-even rule. |
| tax-before-discount | 49.17% | 49.17% | 49.17% | Calculates tax on the subtotal instead of the discounted amount. |
| vip-discount-cap-removed | 23.33% | 23.33% | 23.33% | Removes the 18 percent ceiling on VIP discounts. |
| status-threshold-lowered | 8.75% | 8.75% | 8.75% | Moves the review threshold from $1,000 to $900. |
| money-format-three-decimals | 98.75% | 98.75% | 0.0% | Prints three decimals while preserving the numeric amount. |
| tax-total-line-order-swapped | 98.75% | 98.75% | 0.0% | Swaps two output lines without changing their values. |
| unknown-customer-copy | 0.42% | 0.42% | 0.42% | Changes validation copy for an unsupported customer type. |
