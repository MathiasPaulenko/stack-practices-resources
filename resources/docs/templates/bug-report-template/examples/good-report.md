# Checkout payment sheet does not open on iOS Safari when a discount is applied

## Summary

On iOS Safari, the "Pay now" button registers the tap but the payment sheet never opens when the cart contains discount code FALL10. The same cart opens the sheet on desktop Safari and on iOS Safari without the discount.

## Steps to Reproduce

1. Open `https://staging.example-shop.internal/checkout` in Safari on an iPhone running iOS 18.1.
2. Add SKU `MUG-014` to the cart and continue to checkout.
3. Apply discount code `FALL10`; confirm the total drops from $24.00 to $21.60.
4. Tap "Pay now" once and wait five seconds.

## Expected Behavior

The payment sheet opens with the discounted total of $21.60.

## Actual Behavior

The button enters its pressed state, no payment sheet opens, and no error banner appears. Safari Web Inspector shows:

```text
TypeError: undefined is not an object (evaluating 'discount.eligible')
    applyDiscount — checkout.js:418
    handlePaymentTap — checkout.js:522
```

## Environment

- OS/device: iOS 18.1, iPhone 15
- Browser: Safari 18.1
- App version: 4.2.1, build 20261109
- Environment: staging, checkout service release 2026.11.09-02

## Introduced In

First observed in 4.2.1. The same flow succeeds in 4.2.0 on the same device, so this is probably a regression in the discount rollout.

## Severity

High. iOS Safari users with a discount code cannot complete checkout. Approximately 12% of last week's mobile checkout sessions used a code, according to the checkout funnel dashboard.

## Evidence

- Screen recording: `checkout-ios-discount-fall10.mp4`
- Web Inspector console excerpt copied above
- Request ID for the final cart refresh: `cart-refresh-2026-11-10T14-32-18Z-9f3c`
- No authentication cookie or customer personal data included

## Additional Context

- Frequency: reproduces 10/10 attempts with FALL10; 0/10 attempts without a discount code
- Workaround: remove the discount code or complete checkout on desktop
- Related: cart totals rounding issue BUG-0987, but that bug does not block the payment sheet
