# Public User-Story Case Studies

Short repairs based on real public GitHub issues. The “before” excerpts are abbreviated; open the linked issue for the full context. The rewrites are editorial examples, not claims about what the original teams intended.

## 1. Placeholder template with real work hidden in notes

Source: [18F/cic-site #158 — “CIC page margins differ from paragraphs to bullet lists”](https://github.com/18F/cic-site/issues/158)

Before:

> As a [user or stakeholder type], I want [goal], so that [some reason/business value]
>
> Notes: All non-homepage were observed having different margins when paragraphs and bullet lists were used
>
> Acceptance criteria: z

What failed: the canonical template was present but never filled in. The useful fact was in `Notes`, while the acceptance criterion was the literal letter `z`.

After:

```markdown
As a government user reading cloud procurement guidance,
I want consistent spacing between paragraphs and bullet lists,
so that I can scan long pages without mistaking list items for new sections.

Acceptance criteria:
- Given a non-homepage with a paragraph followed by a bullet list, when the page renders on desktop and mobile widths, then the spacing uses the same vertical rhythm defined for content pages.
- Given a nested bullet list, when the page renders, then nesting changes indentation without changing the outer page margin.
- Given a content page without bullet lists, when the change ships, then its existing spacing is unchanged.

Constraints and non-functional notes:
- Content remains readable without horizontal scrolling at 320 CSS pixels wide.

Out of scope:
- Homepage spacing.
- A broader typography redesign.
```

## 2. Four notification moments compressed into one oversized story

Source: [18F/dol-whd-14c #14 — applicant status updates](https://github.com/18F/dol-whd-14c/issues/14)

Before:

> As an Applicant, I want to receive status updates via email notifications, so that I know where my application is in the process.
>
> Acceptance Criteria: Applicant receives email during the following actions: submission, decision, reminder 60 days out, Expiration

What failed: the user need is clear, but the story bundles four different triggers and states. “Receives email” does not say what observable content or failure behavior counts as done.

After — first vertical slice:

```markdown
As an applicant,
I want an email confirmation when my application is submitted,
so that I know it entered the review process and have a reference for follow-up.

Acceptance criteria:
- Given a valid application submission, when submission succeeds, then the applicant receives an email with the application reference and submitted date.
- Given the email address on the application is invalid or unavailable, when submission succeeds, then the application is still accepted and the missing email delivery is visible to staff.
- Given the same submission confirmation event is processed twice, when the second event arrives, then the applicant does not receive a duplicate email.

Constraints and non-functional notes:
- The confirmation email is sent within 5 minutes of submission for 95% of accepted submissions.

Out of scope:
- Decision emails.
- Renewal reminders.
- Certificate expiration notices.
```

The excluded triggers are not deleted; they become separate stories that can ship independently.

## 3. A spike forced into user-story clothing

Source: [mdn/sprints #968 — “React Spike: Try a single-page architecture for wiki pages”](https://github.com/mdn/sprints/issues/968)

Before:

> As an MDN developer, I want to experiment with single-page architecture and client-side navigation, so I can determine whether this is a realistic path forward for MDN and so I know what the performance of client-side navigation is compared to full page reloads.
>
> Acceptance criteria: client side navigation is working; we have timing data comparing client-side navigation to full page reloads

What failed: this is honest investigative work, but it is not a user-value slice. The useful output is a decision with evidence. Calling it a user story hides the missing timebox and decision output.

After — spike framing:

```markdown
Decision need:
As an MDN technical decision maker,
I want evidence comparing client-side navigation with full page reloads,
so that the team can decide whether to continue investigating a single-page architecture.

Timebox: 3 engineering days.

Acceptance criteria:
- Timing data compares client-side navigation with full page reloads for the same representative wiki pages.
- The write-up records what worked, what failed, and which constraints were not tested.
- The outcome explicitly recommends one next action: implement a further prototype, defer, or reject the approach.

Out of scope:
- Production implementation.
- A complete migration plan.
```

## 4. Enabler work with tasks beside acceptance criteria

Source: [alphagov/govuk-infrastructure #4883 — “Rationalise permissions group names”](https://github.com/alphagov/govuk-infrastructure/issues/4883)

Before:

> As a human onboarding another human, I want the names of the template permission sets to match what they grant, so that there's less confusion when managing permission sets
>
> What’s Needed: compare names, decide if names and purposes match, correct misleading names, update onboarding docs
>
> Acceptance Criteria: names accurately reflect what they do; documentation refers to the new names

What worked: the consumer and operational benefit are concrete. What still blurred the boundary: implementation tasks sit next to acceptance criteria, and the security-sensitive edge case is implicit rather than testable.

After:

```markdown
As a platform operator onboarding a new engineer,
I want permission-set names to match the access they grant,
so that I can assign access without misreading the privilege level.

Acceptance criteria:
- Given the template permission inventory, when names are compared with actual grants, then every misleading name is either renamed or documented as an explicit exception.
- Given onboarding and access documentation that used an old name, when the rename ships, then those references use the new name.
- Given a permission set whose name changes, when the change is reviewed, then its granted access is unchanged unless the difference is documented and approved.
- Given GitHub team names referenced by the permission sets, when they are misleading, then the same rename-or-exception rule is applied.

Constraints and non-functional notes:
- The change must not increase standing production access for any existing engineer.

Out of scope:
- Redesigning the permission model.
- Changing who is eligible for production access.
```
