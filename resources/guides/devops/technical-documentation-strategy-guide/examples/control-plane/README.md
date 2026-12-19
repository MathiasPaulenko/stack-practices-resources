# Copyable documentation control plane

Copy `.github/` and `tools/docs/` into a repository, replace the placeholder team handles in `.github/CODEOWNERS`, and create a `docs-not-needed` label. The pull-request guard is intentionally strict: start by running it as a signal, tune the bypass rules with the team, then make it required once false positives are rare.

The two Python files are byte-identical copies of the canonical toolkit in the companion root. The test suite fails if they drift apart.
