# Code Review Risk-Based Operating System Resources

Companion files for the StackPractices guide on risk-based code review.

Unlike a generic review checklist, this pack focuses on the operating decisions behind review:

- how to triage a change by blast radius;
- what to say when the review conversation is hard;
- what public PR threads show when process and scope break down.

## Files

| File | Purpose |
| --- | --- |
| `src/review-checklist.md` | Risk-based intake checklist for deciding reviewer count, scope, and evidence |
| `src/comment-examples.md` | Copy-adaptable scripts for hard review conversations |
| `src/public-pr-review-cases.json` | Verifiable metrics and quotes extracted from public GitHub PR threads on 2026-12-04 |
| `assets/review-thread-split-request.png` | Kubernetes thread showing a reviewer asking to split a mixed fix/refactor |
| `assets/review-thread-external-contributor.png` | VS Code thread showing design feedback and the external contributor's response |
| `assets/review-thread-hotfix-follow-up.png` | Next.js thread showing the temporary hotfix boundary, merge, and later follow-up |

## Reproduce the public case metrics

The metrics in `public-pr-review-cases.json` were extracted with the GitHub CLI. Example:

```bash
gh pr view 69788 --repo vercel/next.js --json number,title,url,createdAt,mergedAt,reviews,comments,files,additions,deletions,state
```

Review comments and issue comments are separate API objects. Bot accounts and review summaries can distort naive counts, so inspect the raw thread before treating any number as a benchmark. The JSON is evidence for process patterns, not a performance target.

## License

Use and adapt these files inside your team. Keep links to the original public threads when quoting maintainers or contributors.
