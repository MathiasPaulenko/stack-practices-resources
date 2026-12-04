# Risk-Based Review Triage Checklist

Use this at PR intake. The goal is not to classify perfectly; it is to decide how much human attention the change needs and what evidence should exist before merge.

## 1. Count independent concerns

- [ ] The PR does one job: fix, refactor, feature, dependency/config change, or documentation update.
- [ ] Refactoring is not mixed with behavior change.
- [ ] Generated or mechanical changes are separated from hand-written logic.
- [ ] If concerns are mixed, the author has either split them or the reviewer has declared a partial review scope.

## 2. Classify blast radius

| Tier | Typical changes | Default review posture |
| --- | --- | --- |
| Low risk | Docs, copy, comments, isolated test fixes | One reviewer; accuracy and usability |
| Normal | Bug fixes, refactors, ordinary features | Owner or peer review; regression/contract evidence |
| High risk | Payments, authz, security boundaries, release tooling, data migrations | Two reviewers when possible; domain owner plus security/ops perspective |

Escalate when any of these are true, even if the diff is small:

- [ ] The change touches money, credentials, authorization, secrets, or personally identifiable data.
- [ ] The change can corrupt data or make it unrecoverable.
- [ ] The change alters build, release, cache, or deployment behavior.
- [ ] The change affects a public API or contract consumers depend on.
- [ ] The change is hard to roll back.

## 3. Match evidence to the change

### Bug fix

- [ ] Reproduction is described or linked.
- [ ] A regression test fails before the fix and passes after it, or the PR explains why that test is impractical.
- [ ] Nearby sibling cases were checked.

### Refactor

- [ ] The transformation is mechanical.
- [ ] Existing tests are unchanged unless the test itself was wrong.
- [ ] No feature or behavior edit is hidden in the same diff.

### New feature

- [ ] Public API shape, naming, errors, and misuse paths were reviewed before internals.
- [ ] Contract tests and at least one failure-path test exist.
- [ ] A consumer or downstream owner reviewed cross-module changes.

### Dependency or configuration

- [ ] Changelog or release notes were checked.
- [ ] Default behavior changes are called out.
- [ ] Rollout and rollback behavior are explicit.
- [ ] Smoke or integration evidence exists for runtime-impacting changes.

### Security or payment path

- [ ] Abuse cases were reviewed, not just happy paths.
- [ ] Authorization is checked on every mutation.
- [ ] Idempotency and retry behavior are correct.
- [ ] Money uses exact decimal arithmetic.
- [ ] Sensitive data is not logged or exposed.
- [ ] Transaction boundaries are correct.

## 4. Write down the review scope

Before approving, complete this sentence in the PR:

```text
I reviewed [scope] for [risk tier]. I did not review [out-of-scope area].
Blocking evidence required before merge: [evidence].
Follow-up, if any: [issue + owner + date].
```

If that sentence feels bureaucratic for the change, the change is probably low risk. If it feels impossible to write, the review is probably not finished.
