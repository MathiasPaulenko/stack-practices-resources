# Production Readiness Review Template — Companion Resources

Companion files for [Production Readiness Review Template](https://stackpractices.com/docs/production-readiness-review-template/) on StackPractices.

## Files

| File | Purpose |
|------|---------|
| `production-readiness-review-template.md` | Blank fillable PRR — 10 domains with an evidence column per item, risk rubric, decision rules, and sign-off table |
| `example-filled.md` | A real review filled and scored (notification service, conditional pass with tracked findings) |

## How to use

1. Copy `production-readiness-review-template.md` into your team wiki or docs repo.
2. The service owner pre-fills every box with its evidence link and circulates the checklist at least 5 business days before the session.
3. Walk the 10 domains in order; a box only gets checked with the artifact attached.
4. Record every gap in Review Notes and score it with the rubric — High blocks launch, Medium ships tracked, Low is revisited at the next re-review.
5. Collect sign-off per role — engineering, product, security, SRE sign their own domain.
6. Decide: pass, conditional (launch with tracked gaps), or fail (fix and reschedule).
7. Move findings into your issue tracker; unassigned work is unfinished work.

Compare with `example-filled.md` to calibrate finding severity and the pass / conditional / fail decision.
