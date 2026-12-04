# Hard-Case Review Comment Scripts

Copy the shape, not the words. Replace the bracketed parts with the concrete issue, evidence, owner, or date.

## Ask for a split without gatekeeping

```text
This mixes [the backportable fix] with [cleanup/refactoring]. I can review the fix
quickly if we split it. If splitting is not practical, I will review [public contract
and regression test] first and explicitly mark the rest as only skimmed.
```

Why it works: it offers a path instead of punishing the author, and it prevents a silent skim.

## Approve a hotfix without approving the design

```text
Approving for incident mitigation only, not as the final design. Before merge, please
open [issue] for the permanent fix with owner and due date. The follow-up is part of
this fix.
```

Use only when the incident trade-off is real. If this comment appears every week, the hotfix lane has become the default lane.

## Push back on senior code without making it personal

```text
I may be missing context, but this changes [invariant] in [path]. My concern is
[concrete failure]. If you still prefer this trade-off, can you write down why in the
PR? Ownership means you decide; the decision should still be visible later.
```

The goal is not to win the argument. It is to make the decision and the risk visible.

## Teach an external contributor the next step

```text
Thanks for the patch. The behavior is close. Two things block merge: [blocking issue]
and [missing evidence]. Here is an existing test/example with the shape we need:
[link]. If you do not have access to [platform/context], say so and we can help validate it.
```

Do not send new contributors away with only "read the contributing guide". Give them a finish line.

## Close a design disagreement

```text
We are optimizing for different things: [option A] favors [cost/benefit], while
[option B] favors [cost/benefit]. [Owner] decides by [date]. Please record the dissent
and the reason for the decision in the PR; new evidence can reopen it, preference alone cannot.
```

This gives the disagreement a deadline and a memory.

## Declare a partial review honestly

```text
I reviewed [API surface/tests/migration plan] but not [domain internals]. This should
not merge on my approval alone; we need [missing expertise] for that part.
```

An honest partial review is useful. A silent skim is not.
