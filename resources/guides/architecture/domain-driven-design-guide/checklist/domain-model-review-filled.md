# Domain model review checklist — filled for this repository's own aggregate

Dogfooding: the blank checklist applied to `python/order_aggregate.py`
(and its Java/JavaScript twins) on 2026-12-27. This is what an honest
fill looks like, including the uncomfortable answers.

## Invariants

- [x] Three rules, exact enforcement points: "confirmed orders don't
      change" → `Order.add_line` first guard; "no mixed currencies" →
      `Order.add_line` currency check + `Money.add`; "an order confirms
      only with a positive total" → `Order.confirm`.
- [x] Enforcement inside aggregate methods — yes, all guards live in
      `Order`/`Money`, none in callers.
- [ ] Can you list the invariants? — **Partially.** They are documented
      in the module docstring and in the mutation harness (which maps
      15 mutants 1:1 to rules), but they are not greppable rule objects
      like modular-monolith-with-ddd. Cost of the simpler style.
- [x] `confirm` publishes `OrderConfirmed` from inside the aggregate;
      `pull_events` drains exactly once.
- [x] `Money` is immutable (frozen dataclass / final fields / frozen
      object) and equality-compares by value — tested in all three
      languages.

## Boundaries

- [x] Single-context example by design: no cross-context imports exist.
      The question is trivially satisfied — which is exactly why a
      teaching example cannot demonstrate boundary erosion. The corpus
      section covers that in real repos instead.
- [x] Boundary mechanism: not applicable at this scale; documented as
      such rather than faked with ceremony.

## Verification

- [x] Tests violate each invariant on purpose: 16 Python, 15 Java, 16
      JavaScript. Share of domain test files here is 100% — trivially,
      because the repo is only the domain.
- [x] Behavior assertions: rejection type, event payload, drain-once.
- [ ] Exception types pinned? — **Yes for type, no for message**, and
      the mutation run caught it: M14 (message-only change) survived.
      Decided consciously: message text is not contract.
- [x] Inversion experiment: run for real. `mutation/run_mutation.py`,
      15 mutants, 12 killed, 80% score. The M07 survivor taught us the
      empty-order guard is partially redundant with the positive-total
      guard — a finding about the model, not just the tests.

## Model honesty

- [x] The domain (ordering) is documented — as a teaching example,
      declared as such. It is not presented as a real project.
- [x] Names match the ubiquitous language of the guide: order, line,
      confirm, cancel, total.
