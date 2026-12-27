# Domain model review checklist

A checklist for reviewing whether a codebase's domain model is real or
eroded. Derived from reading the six reference implementations in
`corpus/` — every question exists because at least one reference repo
answers it well or badly. Copy it into your review template and fill the
rightmost column.

## Invariants

- [ ] Pick three business rules that matter. Can you point at the exact
      method that enforces each one? If the answer is "the controller
      checks it" or "the database constraint catches it", the rule does
      not live in the model.
- [ ] Are invariants enforced inside aggregate methods, or in
      application services / handlers around them? (Enforcement outside
      the aggregate means callers can skip it.)
- [ ] Can you list the invariants? In the corpus, only
      modular-monolith-with-ddd makes them greppable as named rule
      objects — everywhere else you have to read the aggregate body.
- [ ] Do guarded state transitions publish domain events from inside
      the aggregate, or does some outside caller remember to publish?
- [ ] Are value objects immutable and equality-compared by value, not
      identity?

## Boundaries

- [ ] Does any import/include cross from one bounded context into
      another's internals? (Crossing into a published contract module
      is fine; crossing into the other context's domain package is the
      erosion the research warns about.)
- [ ] Is there a physical enforcement mechanism — separate project,
      module, or service per context — or is the boundary naming
      convention only?
- [ ] Where contexts integrate, is there an anti-corruption layer or do
      foreign types leak into the local model?

## Verification

- [ ] Are there tests that violate each invariant on purpose and assert
      the rejection? Count them. In the corpus the share of domain test
      files ranges from 47% down to 0%.
- [ ] Do domain tests assert behavior (the operation is rejected, the
      event is published) or internal state (a private field changed)?
- [ ] Do tests pin exception types, or only that "something threw"?
      (The mutation run in this repo shows why it matters: a suite that
      cannot tell which guard fired cannot detect a redundant guard.)
- [ ] If you inverted one comparison in an invariant, which test would
      fail? If you don't know, run the experiment.

## Model honesty

- [ ] Is the business domain of the project documented anywhere? (In
      the large-scale study, 25.3% of DDD-structured repos had no
      documented domain at all — structure without a model.)
- [ ] Do the names in the code match the names the business uses, or is
      there translation drift between the two?
