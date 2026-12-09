<!-- GitLab issue template for bug reports. -->
<!-- Usage: copy this file to .gitlab/issue_templates/Bug.md in your repository. -->
<!-- Reference: https://docs.gitlab.com/user/project/description_templates/ -->

## Summary

<!-- One or two sentences: what breaks, where, and under what condition. -->

## Steps to Reproduce

1. Start from [known state: page, account state, feature flag, dataset, or input file]
2. [Action with exact input or command]
3. [Next action]
4. Observe [the point where behavior diverges]

## Expected Behavior

<!-- What should have happened, including the expected output or state. -->

## Actual Behavior

<!-- What happened instead. Quote the exact error text or paste the relevant output. -->

## Environment

- OS/device: [Windows 11 / macOS 15 / iOS 18 / Android 15 / Linux distro]
- Browser/runtime: [Chrome 131 / Safari 18 / Node.js 22.11 / Python 3.13]
- App version/build/commit: [v2.4.1 / build 20261109 / commit sha]
- Deployment environment: [production / staging / local / customer environment]
- URL, endpoint, file, or screen: [exact location]

## Introduced In

<!-- First version or commit where the bug appears, or the last-good/first-bad boundary.
     Write "unknown" if you do not know. -->

## Severity

<!-- Check one and explain impact below: Critical (data loss/security/outage),
     High (core workflow blocked or no workaround), Medium (degraded, workaround exists),
     Low (cosmetic/minor inconvenience). -->

- [ ] Critical
- [ ] High
- [ ] Medium
- [ ] Low

Impact: [who is affected, how often, and what they cannot do]

## Evidence

- Screenshot or short recording: [link or attachment]
- Console error, stack trace, or log excerpt: [paste text, not only a screenshot]
- Failed request/response or request ID: [status, body excerpt, request/trace/correlation ID]
- Redaction check: [ ] I removed tokens, cookies, credentials, customer data, and private URLs that do not need to be public

## Additional Context

- Frequency: [always / x of y attempts / once / unknown]
- Workaround: [exact workaround / none / unknown — do not leave this blank]
- Related issues, MRs, incidents, or feature requests: [links]
- Recent changes that may be related: [deploy, migration, dependency upgrade, feature flag]

<!-- GitLab executes quick actions only when the reporter has permission for them.
     Adapt or delete the next line for your project labels. -->
/label ~bug
